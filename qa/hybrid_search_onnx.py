"""Dev-only E5 ONNX experiment. Export and inference are separate processes."""
import argparse
import json
from pathlib import Path


def export_model(source, output):
    import torch
    import torch.nn.functional as F
    from transformers import AutoModel, AutoTokenizer
    from onnxruntime.quantization import quantize_dynamic, QuantType
    output.mkdir(parents=True, exist_ok=True)
    tokenizer = AutoTokenizer.from_pretrained(source, local_files_only=True,
                                             trust_remote_code=False, use_fast=True)
    if not tokenizer.is_fast or tokenizer.padding_side != "right":
        raise ValueError("Expected fast right-padding E5 tokenizer")
    base = AutoModel.from_pretrained(source, local_files_only=True,
                                    trust_remote_code=False,
                                    attn_implementation="eager").eval()

    class Pooled(torch.nn.Module):
        def __init__(self, model):
            super().__init__()
            self.model = model

        def forward(self, input_ids, attention_mask):
            hidden = self.model(input_ids=input_ids, attention_mask=attention_mask,
                                return_dict=False)[0]
            mask = attention_mask.unsqueeze(-1).to(hidden.dtype)
            pooled = (hidden * mask).sum(dim=1) / mask.sum(dim=1).clamp(min=1)
            return F.normalize(pooled, p=2, dim=1)

    model = Pooled(base).eval()
    example = tokenizer(["query: Teszt.", "passage: Egy hosszabb magyar mondat."],
                        padding=True, truncation=True, max_length=512,
                        return_tensors="pt")
    fp = output / "model.fp32.onnx"
    quant = output / "model.int8.onnx"
    with torch.no_grad():
        torch.onnx.export(model, (example["input_ids"], example["attention_mask"]),
                          str(fp), input_names=["input_ids", "attention_mask"],
                          output_names=["embedding"], opset_version=17, dynamo=False,
                          dynamic_axes={"input_ids": {0: "batch", 1: "sequence"},
                                        "attention_mask": {0: "batch", 1: "sequence"},
                                        "embedding": {0: "batch"}})
    # Quantize only constant-weight MatMul, not embeddings or dynamic attention.
    quantize_dynamic(str(fp), str(quant), weight_type=QuantType.QInt8,
                     op_types_to_quantize=["MatMul"],
                     extra_options={"MatMulConstBOnly": True})
    tokenizer.backend_tokenizer.save(str(output / "tokenizer.json"))
    (output / "encoder.json").write_text(json.dumps({
        "pad_id": tokenizer.pad_token_id, "pad_token": tokenizer.pad_token,
        "max_length": 512, "fp32_bytes": fp.stat().st_size,
        "int8_bytes": quant.stat().st_size,
    }), encoding="utf-8")
    print("ONNX_MODEL", (output / "encoder.json").read_text())


def onnx_model_filename(backend):
    models = {"onnx-fp32": "model.fp32.onnx",
              "onnx-int8": "model.int8.onnx",
              "onnx-compact": "model.compact.onnx"}
    if backend not in models:
        raise ValueError("Unknown ONNX backend")
    return models[backend]


def local_onnx_encoder(path, backend="onnx-int8"):
    # No transformers, torch or network dependency for inference.
    import numpy as np
    import onnxruntime as ort
    from tokenizers import Tokenizer
    path = Path(path)
    config = json.loads((path / "encoder.json").read_text(encoding="utf-8"))
    tokenizer = Tokenizer.from_file(str(path / "tokenizer.json"))
    tokenizer.enable_truncation(max_length=config["max_length"])
    tokenizer.enable_padding(pad_id=config["pad_id"], pad_token=config["pad_token"])
    options = ort.SessionOptions()
    options.intra_op_num_threads = 2
    options.inter_op_num_threads = 1
    session = ort.InferenceSession(str(path / onnx_model_filename(backend)),
                                   sess_options=options,
                                   providers=["CPUExecutionProvider"])

    def encode(batch):
        tokens = tokenizer.encode_batch(batch)
        return session.run(["embedding"], {
            "input_ids": np.asarray([t.ids for t in tokens], dtype=np.int64),
            "attention_mask": np.asarray([t.attention_mask for t in tokens],
                                         dtype=np.int64),
        })[0]

    return encode


def compare_reports(baseline, quantized):
    def keyed(report):
        rows = report["rows"]
        result = {(r["case"], r["repeat"]): r for r in rows}
        if len(result) != len(rows):
            raise ValueError("Duplicate benchmark row")
        return result

    for key in ("documents", "cases", "limit_per_kind", "fixture_sha256"):
        if baseline.get(key) != quantized.get(key):
            raise ValueError("Different benchmark scopes")
    a, b = keyed(baseline), keyed(quantized)
    if a.keys() != b.keys() or not a:
        raise ValueError("Different benchmark cases")
    for k in a:
        if a[k]["category"] != b[k]["category"]:
            raise ValueError("Different benchmark categories")
    wide = {}
    for limit in ("40","80"):
        available_a = all(limit in row.get("wide", {}) for row in a.values())
        available_b = all(limit in row.get("wide", {}) for row in b.values())
        if available_a != available_b:
            raise ValueError("Different wide benchmark scopes")
        if available_a:
            wide[limit] = {
                "regressions": sorted({k[0] for k in a if a[k]["wide"][limit]["complete"]
                                       and not b[k]["wide"][limit]["complete"]}),
                "improvements": sorted({k[0] for k in a if not a[k]["wide"][limit]["complete"]
                                        and b[k]["wide"][limit]["complete"]}),
                "baseline": baseline["wide_hybrid"][limit],
                "candidate": quantized["wide_hybrid"][limit]}
    return {
        "baseline_backend": baseline.get("backend"),
        "candidate_backend": quantized.get("backend"),
        "wide_comparison": wide,
        "paired_samples": len(a),
        "int8_regressions": sorted({k[0] for k in a
                                  if a[k]["hybrid"]["complete"] and
                                  not b[k]["hybrid"]["complete"]}),
        "int8_improvements": sorted({k[0] for k in a
                                   if not a[k]["hybrid"]["complete"] and
                                   b[k]["hybrid"]["complete"]}),
        "torch_query": baseline["query_latency"],
        "int8_query": quantized["query_latency"],
        "torch_peak_rss_bytes": baseline.get("peak_rss_bytes"),
        "int8_peak_rss_bytes": quantized.get("peak_rss_bytes"),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    export = sub.add_parser("export")
    export.add_argument("source", type=Path)
    export.add_argument("output", type=Path)
    compact = sub.add_parser("compact")
    compact.add_argument("directory", type=Path)
    compare = sub.add_parser("compare")
    compare.add_argument("baseline", type=Path)
    compare.add_argument("quantized", type=Path)
    args = parser.parse_args()
    if args.command == "export":
        export_model(args.source, args.output)
    elif args.command == "compact":
        from hybrid_search_compact import compact_embeddings
        result = compact_embeddings(args.directory / "model.int8.onnx",
                                    args.directory / "model.compact.onnx")
        print("COMPACT_MODEL", json.dumps(result))
        (args.directory / "compact.json").write_text(json.dumps(result), encoding="utf-8")
    else:
        result = compare_reports(json.loads(args.baseline.read_text()),
                                 json.loads(args.quantized.read_text()))
        print("ONNX_COMPARISON", json.dumps(result, ensure_ascii=False))
        # A quantization regression fails this experiment, never the stable release.
        return int(bool(result["int8_regressions"] or any(
            scope["regressions"] for scope in result["wide_comparison"].values())))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
