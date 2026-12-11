# FP32 model distribution notice

- Model: intfloat/multilingual-e5-small, exact upstream revision fd1525a9fd15316a2d503bf26ab031a61d056e98.
- Upstream [model card at this revision](https://huggingface.co/intfloat/multilingual-e5-small/blob/fd1525a9fd15316a2d503bf26ab031a61d056e98/README.md) declares MIT. The full model card is retained in the image.
- E5 and multilingual MiniLM source project: Microsoft UniLM; upstream [E5 README](https://github.com/microsoft/unilm/tree/31c5b904ca1bf2afb4c234a6675c683a4e5fc7cd/e5) refers to the repository license. The pinned [MIT license](https://github.com/microsoft/unilm/blob/31c5b904ca1bf2afb4c234a6675c683a4e5fc7cd/LICENSE) (Git blob ae241a567f3de21656c00c7b341a6f8701e405b3) is copied verbatim to qa/UPSTREAM_LICENSE.txt, then to /opt/e5/UPSTREAM_LICENSE.txt and the model checksum manifest.
- Nabu Recall root LICENSE retained at /opt/notices/NABU_RECALL_LICENSE.
- The model weights are exported to ONNX FP32 with masked mean pooling and L2 normalization; no quantization or additional training. This is a derived format, not a new upstream model release.
- Review scope: model and project notices, not an exhaustive audit of every transitive runtime dependency. Standard wheel and OS package notices remain in their installed distributions.
