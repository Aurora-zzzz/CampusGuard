# V2.2 门控校准

开发集按查询切分，校准 89 条，验证 47 条。
有效对用非近邻同域作为代理标签。同查询的所有配对归入同一折。
Embedding compatible / text-embedding-v3 / 1024 维。
阈值 {'min_sparse_score': 0.07, 'min_dense_score': 0.59, 'hybrid_min_sparse': 0.15, 'hybrid_min_dense': 0.59}。验证折负对通过率门槛 10%，PASS。

| 折 | 分组 | 总对数 | Sparse 通过 | Dense 通过 | Hybrid 通过 |
| --- | --- | ---: | ---: | ---: | ---: |
| calibration | positive | 214 | 18 | 35 | 36 |
| calibration | negative | 1905 | 82 | 82 | 89 |
| calibration | near | 17 | 17 | 17 | 17 |
| validation | positive | 104 | 13 | 27 | 27 |
| validation | negative | 1017 | 52 | 70 | 72 |
| validation | near | 7 | 7 | 7 | 7 |
