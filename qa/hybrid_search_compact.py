"""Experimental row-wise INT8 word embeddings; not APP runtime code."""
from pathlib import Path


def compact_embeddings(source, target):
    import numpy as np
    import onnx
    from onnx import helper, numpy_helper, TensorProto

    model = onnx.load(str(source))
    graph = model.graph
    # E5 has a large vocab x hidden-size float word embedding initializer.
    # Require exactly one single-consumer axis-0 Gather on a large FP32 table.
    # Do not silently rewrite position/attention weights or unknown graphs.
    candidates = []
    for weight in graph.initializer:
        if (weight.data_type != TensorProto.FLOAT or len(weight.dims) != 2
                or weight.dims[0] < 100000 or weight.dims[1] < 128):
            continue
        consumers = [node for node in graph.node if weight.name in node.input]
        if len(consumers) != 1:
            continue
        node = consumers[0]
        axis = next((helper.get_attribute_value(a) for a in node.attribute
                     if a.name == "axis"), 0)
        if node.op_type == "Gather" and len(node.input) == 2 and node.input[0] == weight.name and axis == 0:
            candidates.append((weight, node))
    if len(candidates) != 1:
        raise ValueError("Expected exactly one large E5 word embedding Gather")
    weight, node = candidates[0]
    if any(v.name == weight.name for v in graph.input) or any(v.name == weight.name for v in graph.output):
        raise ValueError("Embedding table is an exposed graph input/output")
    table = numpy_helper.to_array(weight)
    rows, width = table.shape
    q = np.empty((rows, width), dtype=np.int8)
    scales = np.empty((rows, 1), dtype=np.float32)
    for start in range(0, rows, 4096):
        end = min(start + 4096, rows)
        block = table[start:end]
        if not np.isfinite(block).all():
            raise ValueError("Non-finite embedding table")
        scale = np.max(np.abs(block), axis=1, keepdims=True) / np.float32(127)
        scale[scale == 0] = 1.0
        scales[start:end] = scale
        q[start:end] = np.clip(np.rint(block / scale), -127, 127).astype(np.int8)
    prefix = "recall_rowwise_int8_"
    names = {x for n in graph.node for x in (*n.input, *n.output)}
    names.update(v.name for v in (*graph.initializer, *graph.input, *graph.output, *graph.value_info))
    new_names = [prefix + suffix for suffix in ("weights", "scales", "q", "s", "float")]
    if names.intersection(new_names):
        raise ValueError("Graph name collision")
    qw, sw, gathered, gs, cast = new_names
    replacement = [
        helper.make_node("Gather", [qw, node.input[1]], [gathered], axis=0),
        helper.make_node("Gather", [sw, node.input[1]], [gs], axis=0),
        helper.make_node("Cast", [gathered], [cast], to=TensorProto.FLOAT),
        helper.make_node("Mul", [cast, gs], list(node.output)),
    ]
    nodes = []
    for current in graph.node:
        if current == node:
            nodes.extend(replacement)
        else:
            nodes.append(current)
    del graph.node[:]
    graph.node.extend(nodes)
    graph.initializer.remove(weight)
    graph.initializer.extend([numpy_helper.from_array(q, qw), numpy_helper.from_array(scales, sw)])
    # The model only gathers selected INT8 rows and their scales before
    # dequantization. No whole-table float reconstruction is in this graph.
    onnx.checker.check_model(model)
    onnx.save(model, str(target))
    return {"embedding_rows": int(rows), "embedding_width": int(width),
            "embedding_original_bytes": int(table.nbytes),
            "embedding_quantized_bytes": int(q.nbytes + scales.nbytes),
            "compact_bytes": Path(target).stat().st_size}
