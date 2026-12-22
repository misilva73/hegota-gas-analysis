# Runtime estimation report

Per-spec NNLS fits of `test_runtime_ms` against `opcount`, one row per (target opcode, test, model_by combo, client).

## Contents

- [ECRECOVER](#ecrecover)

## ECRECOVER

### test_ecrecover — combo `invalid_r`

| client | nobs | R² | target_coef (ms) | p-value | 95% CI |
| --- | --- | --- | --- | --- | --- |
| `besu` | 45 | 0 | 0 | 1.00e+00 | [0, 0] |
| `erigon` | 45 | 0.9729 | 0.0003001 | 1.00e-03 | [0.0002833, 0.0003184] |
| `ethrex` | 45 | 0.7571 | 5.302e-05 | 1.00e-03 | [4.366e-05, 6.118e-05] |
| `geth` | 45 | 0.8182 | 0.0001502 | 1.00e-03 | [0.0001324, 0.0001707] |
| `nethermind` | 45 | 0.02213 | 7.375e-05 | 1.91e-01 | [0, 0.000239] |
| `nimbus` | 45 | 0.9002 | 0.0002423 | 1.00e-03 | [0.0002211, 0.0002704] |
| `reth` | 45 | 0.5001 | 4.031e-05 | 1.00e-03 | [2.905e-05, 4.869e-05] |

<details><summary>besu — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.000
Model:                  NNLS                    Adj. R-squared:         -0.023
No. Observations:       45                                RMSE:          17.51
Df Residuals:           43                                 MAE:          13.09
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const     24.7307      2.5568       0.001     19.9237     29.9576
       opcount      0.0000      0.0000       1.000      0.0000      0.0000
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover__invalid_r__besu__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover__invalid_r__besu__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover__invalid_r__besu__diagnostics.png)

</details>

<details><summary>erigon — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.973
Model:                  NNLS                    Adj. R-squared:          0.972
No. Observations:       45                                RMSE:           1.11
Df Residuals:           43                                 MAE:           0.83
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const      4.3951      0.6053       0.001      3.0974      5.5268
       opcount      0.0003      0.0000       0.001      0.0003      0.0003
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover__invalid_r__erigon__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover__invalid_r__erigon__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover__invalid_r__erigon__diagnostics.png)

</details>

<details><summary>ethrex — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.757
Model:                  NNLS                    Adj. R-squared:          0.751
No. Observations:       45                                RMSE:           0.67
Df Residuals:           43                                 MAE:           0.53
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const      2.1255      0.3173       0.001      1.5533      2.7856
       opcount      0.0001      0.0000       0.001      0.0000      0.0001
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover__invalid_r__ethrex__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover__invalid_r__ethrex__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover__invalid_r__ethrex__diagnostics.png)

</details>

<details><summary>geth — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.818
Model:                  NNLS                    Adj. R-squared:          0.814
No. Observations:       45                                RMSE:           1.57
Df Residuals:           43                                 MAE:           1.19
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const      3.7725      0.8008       0.001      2.2070      5.2049
       opcount      0.0002      0.0000       0.001      0.0001      0.0002
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover__invalid_r__geth__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover__invalid_r__geth__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover__invalid_r__geth__diagnostics.png)

</details>

<details><summary>nethermind — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.022
Model:                  NNLS                    Adj. R-squared:         -0.001
No. Observations:       45                                RMSE:          10.90
Df Residuals:           43                                 MAE:           9.12
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const     26.6117      3.8911       0.001     17.5562     32.1041
       opcount      0.0001      0.0001       0.191      0.0000      0.0002
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover__invalid_r__nethermind__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover__invalid_r__nethermind__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover__invalid_r__nethermind__diagnostics.png)

</details>

<details><summary>nimbus — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.900
Model:                  NNLS                    Adj. R-squared:          0.898
No. Observations:       45                                RMSE:           1.79
Df Residuals:           43                                 MAE:           1.46
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const      4.9552      0.7753       0.001      3.3137      6.2850
       opcount      0.0002      0.0000       0.001      0.0002      0.0003
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover__invalid_r__nimbus__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover__invalid_r__nimbus__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover__invalid_r__nimbus__diagnostics.png)

</details>

<details><summary>reth — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.500
Model:                  NNLS                    Adj. R-squared:          0.488
No. Observations:       45                                RMSE:           0.90
Df Residuals:           43                                 MAE:           0.61
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const      3.4686      0.4030       0.001      2.8131      4.4075
       opcount      0.0000      0.0000       0.001      0.0000      0.0000
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover__invalid_r__reth__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover__invalid_r__reth__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover__invalid_r__reth__diagnostics.png)

</details>

### test_ecrecover — combo `invalid_s`

| client | nobs | R² | target_coef (ms) | p-value | 95% CI |
| --- | --- | --- | --- | --- | --- |
| `besu` | 45 | 0.479 | 8.218e-05 | 1.00e-03 | [5.472e-05, 0.0001127] |
| `erigon` | 45 | 0.9848 | 0.0003251 | 1.00e-03 | [0.0003126, 0.0003367] |
| `ethrex` | 45 | 0.6376 | 5.603e-05 | 1.00e-03 | [4.119e-05, 7.292e-05] |
| `geth` | 45 | 0.9327 | 0.0001596 | 1.00e-03 | [0.0001468, 0.0001733] |
| `nethermind` | 45 | -2.22e-16 | 0 | 1.00e+00 | [0, 6.013e-06] |
| `nimbus` | 45 | 0.9217 | 0.0001517 | 1.00e-03 | [0.0001382, 0.0001654] |
| `reth` | 45 | 0.6785 | 5.112e-05 | 1.00e-03 | [4.17e-05, 6.122e-05] |

<details><summary>besu — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.479
Model:                  NNLS                    Adj. R-squared:          0.467
No. Observations:       45                                RMSE:           1.91
Df Residuals:           43                                 MAE:           1.52
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const     10.9317      1.0193       0.001      8.6960     12.7157
       opcount      0.0001      0.0000       0.001      0.0001      0.0001
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover__invalid_s__besu__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover__invalid_s__besu__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover__invalid_s__besu__diagnostics.png)

</details>

<details><summary>erigon — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.985
Model:                  NNLS                    Adj. R-squared:          0.984
No. Observations:       45                                RMSE:           0.90
Df Residuals:           43                                 MAE:           0.66
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const      2.8792      0.4164       0.001      2.1290      3.7397
       opcount      0.0003      0.0000       0.001      0.0003      0.0003
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover__invalid_s__erigon__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover__invalid_s__erigon__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover__invalid_s__erigon__diagnostics.png)

</details>

<details><summary>ethrex — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.638
Model:                  NNLS                    Adj. R-squared:          0.629
No. Observations:       45                                RMSE:           0.94
Df Residuals:           43                                 MAE:           0.62
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const      1.4743      0.4204       0.001      0.6477      2.2521
       opcount      0.0001      0.0000       0.001      0.0000      0.0001
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover__invalid_s__ethrex__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover__invalid_s__ethrex__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover__invalid_s__ethrex__diagnostics.png)

</details>

<details><summary>geth — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.933
Model:                  NNLS                    Adj. R-squared:          0.931
No. Observations:       45                                RMSE:           0.95
Df Residuals:           43                                 MAE:           0.76
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const      2.8991      0.4989       0.001      1.8661      3.8498
       opcount      0.0002      0.0000       0.001      0.0001      0.0002
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover__invalid_s__geth__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover__invalid_s__geth__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover__invalid_s__geth__diagnostics.png)

</details>

<details><summary>nethermind — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:         -0.000
Model:                  NNLS                    Adj. R-squared:         -0.023
No. Observations:       45                                RMSE:           6.70
Df Residuals:           43                                 MAE:           4.87
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const      9.3342      1.1019       0.001      7.1716     11.4671
       opcount      0.0000      0.0000       1.000      0.0000      0.0000
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover__invalid_s__nethermind__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover__invalid_s__nethermind__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover__invalid_s__nethermind__diagnostics.png)

</details>

<details><summary>nimbus — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.922
Model:                  NNLS                    Adj. R-squared:          0.920
No. Observations:       45                                RMSE:           0.98
Df Residuals:           43                                 MAE:           0.79
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const      3.3471      0.4542       0.001      2.4801      4.2441
       opcount      0.0002      0.0000       0.001      0.0001      0.0002
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover__invalid_s__nimbus__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover__invalid_s__nimbus__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover__invalid_s__nimbus__diagnostics.png)

</details>

<details><summary>reth — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.679
Model:                  NNLS                    Adj. R-squared:          0.671
No. Observations:       45                                RMSE:           0.78
Df Residuals:           43                                 MAE:           0.55
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const      2.7660      0.2795       0.001      2.1986      3.3082
       opcount      0.0001      0.0000       0.001      0.0000      0.0001
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover__invalid_s__reth__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover__invalid_s__reth__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover__invalid_s__reth__diagnostics.png)

</details>

### test_ecrecover — combo `malformed_v`

| client | nobs | R² | target_coef (ms) | p-value | 95% CI |
| --- | --- | --- | --- | --- | --- |
| `besu` | 45 | 0.2462 | 5.434e-05 | 1.00e-03 | [2.673e-05, 8.762e-05] |
| `erigon` | 45 | 0.986 | 0.0003281 | 1.00e-03 | [0.0003159, 0.0003404] |
| `ethrex` | 45 | 0.7949 | 4.715e-05 | 1.00e-03 | [4.007e-05, 5.406e-05] |
| `geth` | 45 | 0.9202 | 0.0001523 | 1.00e-03 | [0.0001409, 0.0001658] |
| `nethermind` | 45 | 0.8129 | 4.759e-05 | 1.00e-03 | [4.126e-05, 5.48e-05] |
| `nimbus` | 45 | 0.9094 | 0.0001421 | 1.00e-03 | [0.0001304, 0.0001556] |
| `reth` | 45 | 0.4967 | 5.296e-05 | 1.00e-03 | [3.569e-05, 7.034e-05] |

<details><summary>besu — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.246
Model:                  NNLS                    Adj. R-squared:          0.229
No. Observations:       45                                RMSE:           2.11
Df Residuals:           43                                 MAE:           1.85
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const     11.4338      1.1460       0.001      8.8737     13.2608
       opcount      0.0001      0.0000       0.001      0.0000      0.0001
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover__malformed_v__besu__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover__malformed_v__besu__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover__malformed_v__besu__diagnostics.png)

</details>

<details><summary>erigon — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.986
Model:                  NNLS                    Adj. R-squared:          0.986
No. Observations:       45                                RMSE:           0.87
Df Residuals:           43                                 MAE:           0.69
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const      2.7163      0.3812       0.001      1.9648      3.4496
       opcount      0.0003      0.0000       0.001      0.0003      0.0003
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover__malformed_v__erigon__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover__malformed_v__erigon__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover__malformed_v__erigon__diagnostics.png)

</details>

<details><summary>ethrex — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.795
Model:                  NNLS                    Adj. R-squared:          0.790
No. Observations:       45                                RMSE:           0.53
Df Residuals:           43                                 MAE:           0.42
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const      1.6824      0.2101       0.001      1.2866      2.1124
       opcount      0.0000      0.0000       0.001      0.0000      0.0001
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover__malformed_v__ethrex__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover__malformed_v__ethrex__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover__malformed_v__ethrex__diagnostics.png)

</details>

<details><summary>geth — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.920
Model:                  NNLS                    Adj. R-squared:          0.918
No. Observations:       45                                RMSE:           1.00
Df Residuals:           43                                 MAE:           0.76
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const      3.3851      0.4966       0.001      2.3587      4.3020
       opcount      0.0002      0.0000       0.001      0.0001      0.0002
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover__malformed_v__geth__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover__malformed_v__geth__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover__malformed_v__geth__diagnostics.png)

</details>

<details><summary>nethermind — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.813
Model:                  NNLS                    Adj. R-squared:          0.809
No. Observations:       45                                RMSE:           0.51
Df Residuals:           43                                 MAE:           0.39
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const      2.1578      0.2035       0.001      1.7325      2.5199
       opcount      0.0000      0.0000       0.001      0.0000      0.0001
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover__malformed_v__nethermind__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover__malformed_v__nethermind__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover__malformed_v__nethermind__diagnostics.png)

</details>

<details><summary>nimbus — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.909
Model:                  NNLS                    Adj. R-squared:          0.907
No. Observations:       45                                RMSE:           1.00
Df Residuals:           43                                 MAE:           0.83
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const      3.3697      0.4534       0.001      2.4069      4.1786
       opcount      0.0001      0.0000       0.001      0.0001      0.0002
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover__malformed_v__nimbus__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover__malformed_v__nimbus__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover__malformed_v__nimbus__diagnostics.png)

</details>

<details><summary>reth — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.497
Model:                  NNLS                    Adj. R-squared:          0.485
No. Observations:       45                                RMSE:           1.19
Df Residuals:           43                                 MAE:           0.89
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const      2.4103      0.4528       0.001      1.5351      3.2952
       opcount      0.0001      0.0000       0.001      0.0000      0.0001
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover__malformed_v__reth__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover__malformed_v__reth__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover__malformed_v__reth__diagnostics.png)

</details>

### test_ecrecover_failure_at_infinity

| client | nobs | R² | target_coef (ms) | p-value | 95% CI |
| --- | --- | --- | --- | --- | --- |
| `besu` | 45 | 0.9416 | 0.006395 | 1.00e-03 | [0.006144, 0.006667] |
| `erigon` | 45 | 0.9361 | 0.007016 | 1.00e-03 | [0.006694, 0.007384] |
| `ethrex` | 45 | 0.9575 | 0.006289 | 1.00e-03 | [0.006064, 0.00655] |
| `geth` | 45 | 0.9526 | 0.007151 | 1.00e-03 | [0.00688, 0.007455] |
| `nethermind` | 45 | 0.9467 | 0.0061 | 1.00e-03 | [0.005895, 0.006349] |
| `nimbus` | 45 | 0.9892 | 0.006135 | 1.00e-03 | [0.005993, 0.006331] |
| `reth` | 45 | 0.9578 | 0.006179 | 1.00e-03 | [0.005908, 0.00653] |

<details><summary>besu — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.942
Model:                  NNLS                    Adj. R-squared:          0.940
No. Observations:       45                                RMSE:          35.09
Df Residuals:           43                                 MAE:          26.46
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const    114.1823     11.8906       0.001     91.2722    137.4814
       opcount      0.0064      0.0001       0.001      0.0061      0.0067
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover_failure_at_infinity__all__besu__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover_failure_at_infinity__all__besu__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover_failure_at_infinity__all__besu__diagnostics.png)

</details>

<details><summary>erigon — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.936
Model:                  NNLS                    Adj. R-squared:          0.935
No. Observations:       45                                RMSE:          40.39
Df Residuals:           43                                 MAE:          32.06
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const     66.9194     13.5897       0.001     39.9881     94.4013
       opcount      0.0070      0.0002       0.001      0.0067      0.0074
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover_failure_at_infinity__all__erigon__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover_failure_at_infinity__all__erigon__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover_failure_at_infinity__all__erigon__diagnostics.png)

</details>

<details><summary>ethrex — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.957
Model:                  NNLS                    Adj. R-squared:          0.957
No. Observations:       45                                RMSE:          29.21
Df Residuals:           43                                 MAE:          22.71
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const     93.2649      9.5825       0.001     74.3554    112.0347
       opcount      0.0063      0.0001       0.001      0.0061      0.0065
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover_failure_at_infinity__all__ethrex__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover_failure_at_infinity__all__ethrex__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover_failure_at_infinity__all__ethrex__diagnostics.png)

</details>

<details><summary>geth — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.953
Model:                  NNLS                    Adj. R-squared:          0.951
No. Observations:       45                                RMSE:          35.17
Df Residuals:           43                                 MAE:          27.61
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const     77.5093     11.4999       0.001     55.3696    100.6093
       opcount      0.0072      0.0001       0.001      0.0069      0.0075
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover_failure_at_infinity__all__geth__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover_failure_at_infinity__all__geth__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover_failure_at_infinity__all__geth__diagnostics.png)

</details>

<details><summary>nethermind — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.947
Model:                  NNLS                    Adj. R-squared:          0.945
No. Observations:       45                                RMSE:          31.90
Df Residuals:           43                                 MAE:          25.25
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const     91.1147      8.9923       0.001     73.6430    109.0280
       opcount      0.0061      0.0001       0.001      0.0059      0.0063
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover_failure_at_infinity__all__nethermind__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover_failure_at_infinity__all__nethermind__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover_failure_at_infinity__all__nethermind__diagnostics.png)

</details>

<details><summary>nimbus — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.989
Model:                  NNLS                    Adj. R-squared:          0.989
No. Observations:       45                                RMSE:          14.13
Df Residuals:           43                                 MAE:          11.79
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const     85.3926      6.7385       0.001     69.8439     96.4686
       opcount      0.0061      0.0001       0.001      0.0060      0.0063
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover_failure_at_infinity__all__nimbus__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover_failure_at_infinity__all__nimbus__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover_failure_at_infinity__all__nimbus__diagnostics.png)

</details>

<details><summary>reth — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.958
Model:                  NNLS                    Adj. R-squared:          0.957
No. Observations:       45                                RMSE:          28.57
Df Residuals:           43                                 MAE:          22.00
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const     86.2544      9.9818       0.001     66.0406    104.5101
       opcount      0.0062      0.0002       0.001      0.0059      0.0065
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover_failure_at_infinity__all__reth__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover_failure_at_infinity__all__reth__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover_failure_at_infinity__all__reth__diagnostics.png)

</details>

### test_ecrecover_out_of_gas_after_recovery

| client | nobs | R² | target_coef (ms) | p-value | 95% CI |
| --- | --- | --- | --- | --- | --- |
| `besu` | 45 | 0.9122 | 0.006037 | 1.00e-03 | [0.00567, 0.006465] |
| `erigon` | 45 | 0.9002 | 0.007365 | 1.00e-03 | [0.006968, 0.007848] |
| `ethrex` | 45 | 0.9482 | 0.006476 | 1.00e-03 | [0.006277, 0.006733] |
| `geth` | 45 | 0.9372 | 0.007501 | 1.00e-03 | [0.007193, 0.00784] |
| `nethermind` | 45 | 0.9449 | 0.006323 | 1.00e-03 | [0.006122, 0.00657] |
| `nimbus` | 45 | 0.98 | 0.006587 | 1.00e-03 | [0.006305, 0.006926] |
| `reth` | 45 | 0.9548 | 0.006232 | 1.00e-03 | [0.006017, 0.006448] |

<details><summary>besu — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.912
Model:                  NNLS                    Adj. R-squared:          0.910
No. Observations:       45                                RMSE:          41.73
Df Residuals:           43                                 MAE:          35.80
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const    163.5536     17.1737       0.001    127.6905    194.5068
       opcount      0.0060      0.0002       0.001      0.0057      0.0065
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover_out_of_gas_after_recovery__all__besu__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover_out_of_gas_after_recovery__all__besu__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover_out_of_gas_after_recovery__all__besu__diagnostics.png)

</details>

<details><summary>erigon — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.900
Model:                  NNLS                    Adj. R-squared:          0.898
No. Observations:       45                                RMSE:          54.64
Df Residuals:           43                                 MAE:          41.30
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const     86.3575     17.4865       0.001     53.2286    124.6269
       opcount      0.0074      0.0002       0.001      0.0070      0.0078
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover_out_of_gas_after_recovery__all__erigon__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover_out_of_gas_after_recovery__all__erigon__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover_out_of_gas_after_recovery__all__erigon__diagnostics.png)

</details>

<details><summary>ethrex — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.948
Model:                  NNLS                    Adj. R-squared:          0.947
No. Observations:       45                                RMSE:          33.73
Df Residuals:           43                                 MAE:          25.91
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const     90.2126      9.5238       0.001     71.9503    110.0888
       opcount      0.0065      0.0001       0.001      0.0063      0.0067
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover_out_of_gas_after_recovery__all__ethrex__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover_out_of_gas_after_recovery__all__ethrex__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover_out_of_gas_after_recovery__all__ethrex__diagnostics.png)

</details>

<details><summary>geth — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.937
Model:                  NNLS                    Adj. R-squared:          0.936
No. Observations:       45                                RMSE:          43.25
Df Residuals:           43                                 MAE:          33.71
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const     90.1635     12.7577       0.001     68.6447    118.0853
       opcount      0.0075      0.0002       0.001      0.0072      0.0078
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover_out_of_gas_after_recovery__all__geth__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover_out_of_gas_after_recovery__all__geth__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover_out_of_gas_after_recovery__all__geth__diagnostics.png)

</details>

<details><summary>nethermind — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.945
Model:                  NNLS                    Adj. R-squared:          0.944
No. Observations:       45                                RMSE:          34.02
Df Residuals:           43                                 MAE:          26.14
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const     94.9430      9.6599       0.001     76.1234    114.2290
       opcount      0.0063      0.0001       0.001      0.0061      0.0066
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover_out_of_gas_after_recovery__all__nethermind__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover_out_of_gas_after_recovery__all__nethermind__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover_out_of_gas_after_recovery__all__nethermind__diagnostics.png)

</details>

<details><summary>nimbus — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.980
Model:                  NNLS                    Adj. R-squared:          0.980
No. Observations:       45                                RMSE:          20.97
Df Residuals:           43                                 MAE:          16.87
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const     74.9389     10.6640       0.001     50.7007     92.4822
       opcount      0.0066      0.0002       0.001      0.0063      0.0069
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover_out_of_gas_after_recovery__all__nimbus__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover_out_of_gas_after_recovery__all__nimbus__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover_out_of_gas_after_recovery__all__nimbus__diagnostics.png)

</details>

<details><summary>reth — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.955
Model:                  NNLS                    Adj. R-squared:          0.954
No. Observations:       45                                RMSE:          30.22
Df Residuals:           43                                 MAE:          23.61
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const     95.4165      9.6021       0.001     78.8299    116.1963
       opcount      0.0062      0.0001       0.001      0.0060      0.0064
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover_out_of_gas_after_recovery__all__reth__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover_out_of_gas_after_recovery__all__reth__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover_out_of_gas_after_recovery__all__reth__diagnostics.png)

</details>

### test_ecrecover_success_warm — combo `kind_ecdsa_disabled_delegation`

| client | nobs | R² | target_coef (ms) | p-value | 95% CI |
| --- | --- | --- | --- | --- | --- |
| `besu` | 45 | 0.9843 | 0.009847 | 1.00e-03 | [0.009448, 0.01026] |
| `erigon` | 45 | 0.9396 | 0.007433 | 1.00e-03 | [0.007099, 0.007799] |
| `ethrex` | 45 | 0.9747 | 0.009385 | 1.00e-03 | [0.009047, 0.009818] |
| `geth` | 45 | 0.9491 | 0.009092 | 1.00e-03 | [0.00856, 0.009659] |
| `nethermind` | 45 | 0.947 | 0.01023 | 1.00e-03 | [0.009723, 0.01076] |
| `nimbus` | 45 | 0.9793 | 0.007353 | 1.00e-03 | [0.006951, 0.007683] |
| `reth` | 45 | 0.9867 | 0.008842 | 1.00e-03 | [0.00859, 0.009137] |

<details><summary>besu — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.984
Model:                  NNLS                    Adj. R-squared:          0.984
No. Observations:       45                                RMSE:          25.76
Df Residuals:           43                                 MAE:          20.11
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const    166.2270     11.2650       0.001    147.0004    191.5433
       opcount      0.0098      0.0002       0.001      0.0094      0.0103
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_ecdsa_disabled_delegation__besu__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_ecdsa_disabled_delegation__besu__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_ecdsa_disabled_delegation__besu__diagnostics.png)

</details>

<details><summary>erigon — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.940
Model:                  NNLS                    Adj. R-squared:          0.938
No. Observations:       45                                RMSE:          39.07
Df Residuals:           43                                 MAE:          30.64
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const     76.2414     12.8279       0.001     51.1380    102.9037
       opcount      0.0074      0.0002       0.001      0.0071      0.0078
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_ecdsa_disabled_delegation__erigon__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_ecdsa_disabled_delegation__erigon__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_ecdsa_disabled_delegation__erigon__diagnostics.png)

</details>

<details><summary>ethrex — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.975
Model:                  NNLS                    Adj. R-squared:          0.974
No. Observations:       45                                RMSE:          31.39
Df Residuals:           43                                 MAE:          24.50
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const     74.7457     11.1326       0.001     53.0926     96.9275
       opcount      0.0094      0.0002       0.001      0.0090      0.0098
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_ecdsa_disabled_delegation__ethrex__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_ecdsa_disabled_delegation__ethrex__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_ecdsa_disabled_delegation__ethrex__diagnostics.png)

</details>

<details><summary>geth — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.949
Model:                  NNLS                    Adj. R-squared:          0.948
No. Observations:       45                                RMSE:          43.66
Df Residuals:           43                                 MAE:          35.97
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const     81.6825     16.7908       0.001     49.9276    115.8329
       opcount      0.0091      0.0003       0.001      0.0086      0.0097
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_ecdsa_disabled_delegation__geth__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_ecdsa_disabled_delegation__geth__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_ecdsa_disabled_delegation__geth__diagnostics.png)

</details>

<details><summary>nethermind — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.947
Model:                  NNLS                    Adj. R-squared:          0.946
No. Observations:       45                                RMSE:          50.15
Df Residuals:           43                                 MAE:          41.14
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const     65.8309     18.1322       0.001     29.5932    102.6708
       opcount      0.0102      0.0003       0.001      0.0097      0.0108
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_ecdsa_disabled_delegation__nethermind__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_ecdsa_disabled_delegation__nethermind__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_ecdsa_disabled_delegation__nethermind__diagnostics.png)

</details>

<details><summary>nimbus — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.979
Model:                  NNLS                    Adj. R-squared:          0.979
No. Observations:       45                                RMSE:          22.19
Df Residuals:           43                                 MAE:          17.67
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const     86.8759      9.9801       0.001     66.6496    106.9461
       opcount      0.0074      0.0002       0.001      0.0070      0.0077
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_ecdsa_disabled_delegation__nimbus__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_ecdsa_disabled_delegation__nimbus__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_ecdsa_disabled_delegation__nimbus__diagnostics.png)

</details>

<details><summary>reth — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.987
Model:                  NNLS                    Adj. R-squared:          0.986
No. Observations:       45                                RMSE:          21.28
Df Residuals:           43                                 MAE:          17.33
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const     91.1942      8.2836       0.001     73.9719    105.8598
       opcount      0.0088      0.0001       0.001      0.0086      0.0091
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_ecdsa_disabled_delegation__reth__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_ecdsa_disabled_delegation__reth__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_ecdsa_disabled_delegation__reth__diagnostics.png)

</details>

### test_ecrecover_success_warm — combo `kind_eip7702_delegation`

| client | nobs | R² | target_coef (ms) | p-value | 95% CI |
| --- | --- | --- | --- | --- | --- |
| `besu` | 45 | 0.984 | 0.009317 | 1.00e-03 | [0.009013, 0.00962] |
| `erigon` | 45 | 0.94 | 0.007443 | 1.00e-03 | [0.007119, 0.007813] |
| `ethrex` | 45 | 0.9805 | 0.009199 | 1.00e-03 | [0.008882, 0.009527] |
| `geth` | 45 | 0.954 | 0.009092 | 1.00e-03 | [0.008613, 0.009599] |
| `nethermind` | 45 | 0.9573 | 0.008951 | 1.00e-03 | [0.00848, 0.009521] |
| `nimbus` | 45 | 0.9819 | 0.007047 | 1.00e-03 | [0.006696, 0.007372] |
| `reth` | 45 | 0.9753 | 0.00861 | 1.00e-03 | [0.008306, 0.008936] |

<details><summary>besu — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.984
Model:                  NNLS                    Adj. R-squared:          0.984
No. Observations:       45                                RMSE:          24.63
Df Residuals:           43                                 MAE:          19.62
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const    163.6788      9.0812       0.001    147.8547    183.0902
       opcount      0.0093      0.0002       0.001      0.0090      0.0096
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_eip7702_delegation__besu__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_eip7702_delegation__besu__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_eip7702_delegation__besu__diagnostics.png)

</details>

<details><summary>erigon — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.940
Model:                  NNLS                    Adj. R-squared:          0.939
No. Observations:       45                                RMSE:          39.01
Df Residuals:           43                                 MAE:          31.49
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const     68.6905     13.3021       0.001     42.5534     95.8817
       opcount      0.0074      0.0002       0.001      0.0071      0.0078
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_eip7702_delegation__erigon__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_eip7702_delegation__erigon__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_eip7702_delegation__erigon__diagnostics.png)

</details>

<details><summary>ethrex — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.981
Model:                  NNLS                    Adj. R-squared:          0.980
No. Observations:       45                                RMSE:          26.87
Df Residuals:           43                                 MAE:          20.77
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const     92.3843      9.9843       0.001     72.0627    112.3183
       opcount      0.0092      0.0002       0.001      0.0089      0.0095
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_eip7702_delegation__ethrex__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_eip7702_delegation__ethrex__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_eip7702_delegation__ethrex__diagnostics.png)

</details>

<details><summary>geth — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.954
Model:                  NNLS                    Adj. R-squared:          0.953
No. Observations:       45                                RMSE:          41.42
Df Residuals:           43                                 MAE:          34.28
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const     74.0621     15.1894       0.001     45.3716    108.6192
       opcount      0.0091      0.0002       0.001      0.0086      0.0096
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_eip7702_delegation__geth__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_eip7702_delegation__geth__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_eip7702_delegation__geth__diagnostics.png)

</details>

<details><summary>nethermind — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.957
Model:                  NNLS                    Adj. R-squared:          0.956
No. Observations:       45                                RMSE:          39.18
Df Residuals:           43                                 MAE:          30.72
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const     62.7894     16.9786       0.001     28.2777     95.0149
       opcount      0.0090      0.0003       0.001      0.0085      0.0095
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_eip7702_delegation__nethermind__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_eip7702_delegation__nethermind__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_eip7702_delegation__nethermind__diagnostics.png)

</details>

<details><summary>nimbus — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.982
Model:                  NNLS                    Adj. R-squared:          0.981
No. Observations:       45                                RMSE:          19.86
Df Residuals:           43                                 MAE:          16.02
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const     96.6812     10.9487       0.001     74.2483    117.1961
       opcount      0.0070      0.0002       0.001      0.0067      0.0074
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_eip7702_delegation__nimbus__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_eip7702_delegation__nimbus__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_eip7702_delegation__nimbus__diagnostics.png)

</details>

<details><summary>reth — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.975
Model:                  NNLS                    Adj. R-squared:          0.975
No. Observations:       45                                RMSE:          28.43
Df Residuals:           43                                 MAE:          23.21
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const    100.9871     10.8670       0.001     79.2835    121.0440
       opcount      0.0086      0.0002       0.001      0.0083      0.0089
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_eip7702_delegation__reth__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_eip7702_delegation__reth__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_eip7702_delegation__reth__diagnostics.png)

</details>

### test_ecrecover_success_warm — combo `kind_empty_code_absent`

| client | nobs | R² | target_coef (ms) | p-value | 95% CI |
| --- | --- | --- | --- | --- | --- |
| `besu` | 45 | 0.9794 | 0.009107 | 1.00e-03 | [0.008765, 0.009434] |
| `erigon` | 45 | 0.943 | 0.007445 | 1.00e-03 | [0.007135, 0.007786] |
| `ethrex` | 45 | 0.9639 | 0.008451 | 1.00e-03 | [0.008034, 0.008924] |
| `geth` | 45 | 0.9703 | 0.009174 | 1.00e-03 | [0.008806, 0.009642] |
| `nethermind` | 45 | 0.9487 | 0.008469 | 1.00e-03 | [0.008027, 0.009064] |
| `nimbus` | 45 | 0.9737 | 0.007215 | 1.00e-03 | [0.006809, 0.007657] |
| `reth` | 45 | 0.9722 | 0.008492 | 1.00e-03 | [0.008025, 0.008935] |

<details><summary>besu — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.979
Model:                  NNLS                    Adj. R-squared:          0.979
No. Observations:       45                                RMSE:          27.42
Df Residuals:           43                                 MAE:          21.90
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const    173.3316      9.8273       0.001    157.4214    195.8940
       opcount      0.0091      0.0002       0.001      0.0088      0.0094
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_empty_code_absent__besu__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_empty_code_absent__besu__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_empty_code_absent__besu__diagnostics.png)

</details>

<details><summary>erigon — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.943
Model:                  NNLS                    Adj. R-squared:          0.942
No. Observations:       45                                RMSE:          37.96
Df Residuals:           43                                 MAE:          29.05
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const     69.4349     12.5457       0.001     46.2321     97.0148
       opcount      0.0074      0.0002       0.001      0.0071      0.0078
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_empty_code_absent__erigon__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_empty_code_absent__erigon__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_empty_code_absent__erigon__diagnostics.png)

</details>

<details><summary>ethrex — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.964
Model:                  NNLS                    Adj. R-squared:          0.963
No. Observations:       45                                RMSE:          33.91
Df Residuals:           43                                 MAE:          28.48
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const    126.1832     13.4908       0.001     99.7218    151.1520
       opcount      0.0085      0.0002       0.001      0.0080      0.0089
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_empty_code_absent__ethrex__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_empty_code_absent__ethrex__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_empty_code_absent__ethrex__diagnostics.png)

</details>

<details><summary>geth — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.970
Model:                  NNLS                    Adj. R-squared:          0.970
No. Observations:       45                                RMSE:          33.30
Df Residuals:           43                                 MAE:          27.27
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const     67.7738     12.9007       0.001     41.9318     91.0919
       opcount      0.0092      0.0002       0.001      0.0088      0.0096
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_empty_code_absent__geth__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_empty_code_absent__geth__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_empty_code_absent__geth__diagnostics.png)

</details>

<details><summary>nethermind — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.949
Model:                  NNLS                    Adj. R-squared:          0.947
No. Observations:       45                                RMSE:          40.86
Df Residuals:           43                                 MAE:          34.16
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const     88.6252     16.3577       0.001     53.5475    118.7463
       opcount      0.0085      0.0003       0.001      0.0080      0.0091
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_empty_code_absent__nethermind__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_empty_code_absent__nethermind__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_empty_code_absent__nethermind__diagnostics.png)

</details>

<details><summary>nimbus — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.974
Model:                  NNLS                    Adj. R-squared:          0.973
No. Observations:       45                                RMSE:          24.58
Df Residuals:           43                                 MAE:          20.68
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const     91.0818     12.3448       0.001     62.5326    111.8658
       opcount      0.0072      0.0002       0.001      0.0068      0.0077
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_empty_code_absent__nimbus__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_empty_code_absent__nimbus__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_empty_code_absent__nimbus__diagnostics.png)

</details>

<details><summary>reth — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.972
Model:                  NNLS                    Adj. R-squared:          0.972
No. Observations:       45                                RMSE:          29.78
Df Residuals:           43                                 MAE:          22.61
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const     98.6504     12.3598       0.001     74.7649    122.6377
       opcount      0.0085      0.0002       0.001      0.0080      0.0089
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_empty_code_absent__reth__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_empty_code_absent__reth__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_empty_code_absent__reth__diagnostics.png)

</details>

### test_ecrecover_success_warm — combo `kind_empty_code_existing`

| client | nobs | R² | target_coef (ms) | p-value | 95% CI |
| --- | --- | --- | --- | --- | --- |
| `besu` | 45 | 0.9825 | 0.009211 | 1.00e-03 | [0.008881, 0.009549] |
| `erigon` | 45 | 0.9395 | 0.007326 | 1.00e-03 | [0.007006, 0.007752] |
| `ethrex` | 45 | 0.9804 | 0.009374 | 1.00e-03 | [0.009081, 0.0097] |
| `geth` | 45 | 0.9394 | 0.008541 | 1.00e-03 | [0.008075, 0.009078] |
| `nethermind` | 45 | 0.9624 | 0.008523 | 1.00e-03 | [0.008159, 0.008931] |
| `nimbus` | 45 | 0.9774 | 0.007422 | 1.00e-03 | [0.007047, 0.007825] |
| `reth` | 45 | 0.9776 | 0.008424 | 1.00e-03 | [0.008112, 0.008797] |

<details><summary>besu — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.983
Model:                  NNLS                    Adj. R-squared:          0.982
No. Observations:       45                                RMSE:          25.48
Df Residuals:           43                                 MAE:          21.37
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const    159.0668     10.5306       0.001    140.0543    182.2262
       opcount      0.0092      0.0002       0.001      0.0089      0.0095
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_empty_code_existing__besu__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_empty_code_existing__besu__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_empty_code_existing__besu__diagnostics.png)

</details>

<details><summary>erigon — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.940
Model:                  NNLS                    Adj. R-squared:          0.938
No. Observations:       45                                RMSE:          38.56
Df Residuals:           43                                 MAE:          30.54
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const     72.9454     12.8486       0.001     46.7289     98.1892
       opcount      0.0073      0.0002       0.001      0.0070      0.0078
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_empty_code_existing__erigon__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_empty_code_existing__erigon__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_empty_code_existing__erigon__diagnostics.png)

</details>

<details><summary>ethrex — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.980
Model:                  NNLS                    Adj. R-squared:          0.980
No. Observations:       45                                RMSE:          27.52
Df Residuals:           43                                 MAE:          22.45
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const     86.6637      9.2988       0.001     69.2919    105.0648
       opcount      0.0094      0.0002       0.001      0.0091      0.0097
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_empty_code_existing__ethrex__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_empty_code_existing__ethrex__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_empty_code_existing__ethrex__diagnostics.png)

</details>

<details><summary>geth — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.939
Model:                  NNLS                    Adj. R-squared:          0.938
No. Observations:       45                                RMSE:          44.97
Df Residuals:           43                                 MAE:          36.12
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const     96.6571     16.4927       0.001     67.2378    130.2533
       opcount      0.0085      0.0003       0.001      0.0081      0.0091
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_empty_code_existing__geth__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_empty_code_existing__geth__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_empty_code_existing__geth__diagnostics.png)

</details>

<details><summary>nethermind — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.962
Model:                  NNLS                    Adj. R-squared:          0.962
No. Observations:       45                                RMSE:          34.95
Df Residuals:           43                                 MAE:          26.05
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const     78.9420     13.4812       0.001     53.0241    105.4797
       opcount      0.0085      0.0002       0.001      0.0082      0.0089
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_empty_code_existing__nethermind__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_empty_code_existing__nethermind__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_empty_code_existing__nethermind__diagnostics.png)

</details>

<details><summary>nimbus — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.977
Model:                  NNLS                    Adj. R-squared:          0.977
No. Observations:       45                                RMSE:          23.41
Df Residuals:           43                                 MAE:          20.20
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const     70.2095     11.4352       0.001     44.2693     90.1853
       opcount      0.0074      0.0002       0.001      0.0070      0.0078
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_empty_code_existing__nimbus__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_empty_code_existing__nimbus__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_empty_code_existing__nimbus__diagnostics.png)

</details>

<details><summary>reth — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.978
Model:                  NNLS                    Adj. R-squared:          0.977
No. Observations:       45                                RMSE:          26.42
Df Residuals:           43                                 MAE:          22.16
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const    107.7286     10.9384       0.001     85.1702    128.2574
       opcount      0.0084      0.0002       0.001      0.0081      0.0088
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_empty_code_existing__reth__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_empty_code_existing__reth__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_empty_code_existing__reth__diagnostics.png)

</details>

### test_ecrecover_success_warm — combo `kind_max_size_code`

| client | nobs | R² | target_coef (ms) | p-value | 95% CI |
| --- | --- | --- | --- | --- | --- |
| `besu` | 45 | 0.9829 | 0.01008 | 1.00e-03 | [0.009715, 0.01047] |
| `erigon` | 45 | 0.939 | 0.007351 | 1.00e-03 | [0.007049, 0.007711] |
| `ethrex` | 45 | 0.9752 | 0.009334 | 1.00e-03 | [0.008975, 0.009713] |
| `geth` | 45 | 0.9385 | 0.009043 | 1.00e-03 | [0.008601, 0.009605] |
| `nethermind` | 45 | 0.9417 | 0.009455 | 1.00e-03 | [0.008966, 0.01004] |
| `nimbus` | 45 | 0.9801 | 0.007359 | 1.00e-03 | [0.006968, 0.007732] |
| `reth` | 45 | 0.9812 | 0.008905 | 1.00e-03 | [0.008643, 0.009187] |

<details><summary>besu — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.983
Model:                  NNLS                    Adj. R-squared:          0.983
No. Observations:       45                                RMSE:          27.57
Df Residuals:           43                                 MAE:          21.69
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const    152.3187     10.5533       0.001    133.4286    174.3567
       opcount      0.0101      0.0002       0.001      0.0097      0.0105
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_max_size_code__besu__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_max_size_code__besu__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_max_size_code__besu__diagnostics.png)

</details>

<details><summary>erigon — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.939
Model:                  NNLS                    Adj. R-squared:          0.938
No. Observations:       45                                RMSE:          38.87
Df Residuals:           43                                 MAE:          29.86
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const     81.6099     13.0867       0.001     56.3112    107.0147
       opcount      0.0074      0.0002       0.001      0.0070      0.0077
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_max_size_code__erigon__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_max_size_code__erigon__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_max_size_code__erigon__diagnostics.png)

</details>

<details><summary>ethrex — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.975
Model:                  NNLS                    Adj. R-squared:          0.975
No. Observations:       45                                RMSE:          30.87
Df Residuals:           43                                 MAE:          24.70
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const     80.1823     11.3294       0.001     58.2410    102.9542
       opcount      0.0093      0.0002       0.001      0.0090      0.0097
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_max_size_code__ethrex__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_max_size_code__ethrex__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_max_size_code__ethrex__diagnostics.png)

</details>

<details><summary>geth — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.938
Model:                  NNLS                    Adj. R-squared:          0.937
No. Observations:       45                                RMSE:          48.02
Df Residuals:           43                                 MAE:          38.66
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const     78.6709     15.7112       0.001     49.3702    109.9208
       opcount      0.0090      0.0003       0.001      0.0086      0.0096
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_max_size_code__geth__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_max_size_code__geth__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_max_size_code__geth__diagnostics.png)

</details>

<details><summary>nethermind — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.942
Model:                  NNLS                    Adj. R-squared:          0.940
No. Observations:       45                                RMSE:          48.80
Df Residuals:           43                                 MAE:          37.77
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const     90.8366     18.8025       0.001     54.7915    125.3529
       opcount      0.0095      0.0003       0.001      0.0090      0.0100
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_max_size_code__nethermind__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_max_size_code__nethermind__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_max_size_code__nethermind__diagnostics.png)

</details>

<details><summary>nimbus — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.980
Model:                  NNLS                    Adj. R-squared:          0.980
No. Observations:       45                                RMSE:          21.73
Df Residuals:           43                                 MAE:          17.91
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const     82.6486     10.7046       0.001     59.5757    102.6943
       opcount      0.0074      0.0002       0.001      0.0070      0.0077
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_max_size_code__nimbus__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_max_size_code__nimbus__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_max_size_code__nimbus__diagnostics.png)

</details>

<details><summary>reth — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.981
Model:                  NNLS                    Adj. R-squared:          0.981
No. Observations:       45                                RMSE:          25.55
Df Residuals:           43                                 MAE:          21.83
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const     79.7429      9.5545       0.001     59.8702     97.3370
       opcount      0.0089      0.0001       0.001      0.0086      0.0092
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_max_size_code__reth__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_max_size_code__reth__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_max_size_code__reth__diagnostics.png)

</details>

### test_ecrecover_success_warm — combo `kind_small_code`

| client | nobs | R² | target_coef (ms) | p-value | 95% CI |
| --- | --- | --- | --- | --- | --- |
| `besu` | 45 | 0.9774 | 0.01016 | 1.00e-03 | [0.009773, 0.01059] |
| `erigon` | 45 | 0.9371 | 0.007458 | 1.00e-03 | [0.007128, 0.007853] |
| `ethrex` | 45 | 0.9837 | 0.0094 | 1.00e-03 | [0.0091, 0.009772] |
| `geth` | 45 | 0.946 | 0.009249 | 1.00e-03 | [0.00872, 0.009817] |
| `nethermind` | 45 | 0.9419 | 0.00957 | 1.00e-03 | [0.008998, 0.01017] |
| `nimbus` | 45 | 0.9827 | 0.007129 | 1.00e-03 | [0.006784, 0.007474] |
| `reth` | 45 | 0.9866 | 0.008815 | 1.00e-03 | [0.008561, 0.009076] |

<details><summary>besu — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.977
Model:                  NNLS                    Adj. R-squared:          0.977
No. Observations:       45                                RMSE:          32.02
Df Residuals:           43                                 MAE:          25.88
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const    154.4467     11.3646       0.001    132.8782    178.5653
       opcount      0.0102      0.0002       0.001      0.0098      0.0106
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_small_code__besu__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_small_code__besu__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_small_code__besu__diagnostics.png)

</details>

<details><summary>erigon — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.937
Model:                  NNLS                    Adj. R-squared:          0.936
No. Observations:       45                                RMSE:          40.08
Df Residuals:           43                                 MAE:          30.90
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const     73.4398     13.3649       0.001     48.5621    101.2924
       opcount      0.0075      0.0002       0.001      0.0071      0.0079
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_small_code__erigon__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_small_code__erigon__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_small_code__erigon__diagnostics.png)

</details>

<details><summary>ethrex — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.984
Model:                  NNLS                    Adj. R-squared:          0.983
No. Observations:       45                                RMSE:          25.07
Df Residuals:           43                                 MAE:          21.97
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const     78.2370      9.7941       0.001     57.0652     96.6499
       opcount      0.0094      0.0002       0.001      0.0091      0.0098
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_small_code__ethrex__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_small_code__ethrex__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_small_code__ethrex__diagnostics.png)

</details>

<details><summary>geth — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.946
Model:                  NNLS                    Adj. R-squared:          0.945
No. Observations:       45                                RMSE:          45.85
Df Residuals:           43                                 MAE:          36.50
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const     75.8436     16.8290       0.001     47.0327    112.6335
       opcount      0.0092      0.0003       0.001      0.0087      0.0098
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_small_code__geth__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_small_code__geth__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_small_code__geth__diagnostics.png)

</details>

<details><summary>nethermind — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.942
Model:                  NNLS                    Adj. R-squared:          0.941
No. Observations:       45                                RMSE:          49.30
Df Residuals:           43                                 MAE:          41.15
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const    103.0531     17.1026       0.001     71.2269    138.2973
       opcount      0.0096      0.0003       0.001      0.0090      0.0102
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_small_code__nethermind__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_small_code__nethermind__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_small_code__nethermind__diagnostics.png)

</details>

<details><summary>nimbus — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.983
Model:                  NNLS                    Adj. R-squared:          0.982
No. Observations:       45                                RMSE:          19.64
Df Residuals:           43                                 MAE:          15.52
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const    101.2359      9.7657       0.001     80.8605    119.3770
       opcount      0.0071      0.0002       0.001      0.0068      0.0075
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_small_code__nimbus__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_small_code__nimbus__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_small_code__nimbus__diagnostics.png)

</details>

<details><summary>reth — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.987
Model:                  NNLS                    Adj. R-squared:          0.986
No. Observations:       45                                RMSE:          21.35
Df Residuals:           43                                 MAE:          17.58
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const     85.6482      8.2389       0.001     69.3067    101.4040
       opcount      0.0088      0.0001       0.001      0.0086      0.0091
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_small_code__reth__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_small_code__reth__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_warm__kind_small_code__reth__diagnostics.png)

</details>

### test_ecrecover_success_distinct_signers — combo `kind_ecdsa_disabled_delegation`

| client | nobs | R² | target_coef (ms) | p-value | 95% CI |
| --- | --- | --- | --- | --- | --- |
| `besu` | 45 | 0.995 | 0.02524 | 1.00e-03 | [0.02471, 0.02583] |
| `erigon` | 45 | 0.973 | 0.01184 | 1.00e-03 | [0.01144, 0.0123] |
| `ethrex` | 45 | 0.9518 | 0.01704 | 1.00e-03 | [0.01581, 0.01817] |
| `geth` | 45 | 0.9884 | 0.02565 | 1.00e-03 | [0.02487, 0.02659] |
| `nethermind` | 45 | 0.9895 | 0.02004 | 1.00e-03 | [0.01943, 0.02064] |
| `nimbus` | 45 | 0.5802 | 0.01395 | 1.00e-03 | [0.008653, 0.01762] |
| `reth` | 45 | 0.9876 | 0.01346 | 1.00e-03 | [0.01305, 0.01392] |

<details><summary>besu — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.995
Model:                  NNLS                    Adj. R-squared:          0.995
No. Observations:       45                                RMSE:          17.01
Df Residuals:           43                                 MAE:          13.02
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const    424.5802      7.0774       0.001    410.0344    437.6271
       opcount      0.0252      0.0003       0.001      0.0247      0.0258
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_ecdsa_disabled_delegation__besu__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_ecdsa_disabled_delegation__besu__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_ecdsa_disabled_delegation__besu__diagnostics.png)

</details>

<details><summary>erigon — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.973
Model:                  NNLS                    Adj. R-squared:          0.972
No. Observations:       45                                RMSE:          18.75
Df Residuals:           43                                 MAE:          14.64
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const     44.0042      6.2666       0.001     32.2092     57.0317
       opcount      0.0118      0.0002       0.001      0.0114      0.0123
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_ecdsa_disabled_delegation__erigon__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_ecdsa_disabled_delegation__erigon__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_ecdsa_disabled_delegation__erigon__diagnostics.png)

</details>

<details><summary>ethrex — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.952
Model:                  NNLS                    Adj. R-squared:          0.951
No. Observations:       45                                RMSE:          36.44
Df Residuals:           43                                 MAE:          29.96
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const     72.7070     18.4816       0.001     39.6528    110.6086
       opcount      0.0170      0.0006       0.001      0.0158      0.0182
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_ecdsa_disabled_delegation__ethrex__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_ecdsa_disabled_delegation__ethrex__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_ecdsa_disabled_delegation__ethrex__diagnostics.png)

</details>

<details><summary>geth — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.988
Model:                  NNLS                    Adj. R-squared:          0.988
No. Observations:       45                                RMSE:          26.42
Df Residuals:           43                                 MAE:          19.30
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const     82.0950     10.0614       0.001     61.2615    101.7770
       opcount      0.0256      0.0004       0.001      0.0249      0.0266
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_ecdsa_disabled_delegation__geth__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_ecdsa_disabled_delegation__geth__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_ecdsa_disabled_delegation__geth__diagnostics.png)

</details>

<details><summary>nethermind — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.990
Model:                  NNLS                    Adj. R-squared:          0.989
No. Observations:       45                                RMSE:          19.62
Df Residuals:           43                                 MAE:          15.44
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const     91.1630      9.0759       0.001     72.6688    109.0909
       opcount      0.0200      0.0003       0.001      0.0194      0.0206
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_ecdsa_disabled_delegation__nethermind__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_ecdsa_disabled_delegation__nethermind__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_ecdsa_disabled_delegation__nethermind__diagnostics.png)

</details>

<details><summary>nimbus — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.580
Model:                  NNLS                    Adj. R-squared:          0.570
No. Observations:       45                                RMSE:         112.76
Df Residuals:           43                                 MAE:          54.54
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const    420.4132     80.0968       0.001    295.9831    595.1531
       opcount      0.0139      0.0024       0.001      0.0087      0.0176
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_ecdsa_disabled_delegation__nimbus__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_ecdsa_disabled_delegation__nimbus__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_ecdsa_disabled_delegation__nimbus__diagnostics.png)

</details>

<details><summary>reth — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.988
Model:                  NNLS                    Adj. R-squared:          0.987
No. Observations:       45                                RMSE:          14.33
Df Residuals:           43                                 MAE:          11.50
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const     39.0616      5.4443       0.001     28.9216     51.0525
       opcount      0.0135      0.0002       0.001      0.0130      0.0139
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_ecdsa_disabled_delegation__reth__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_ecdsa_disabled_delegation__reth__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_ecdsa_disabled_delegation__reth__diagnostics.png)

</details>

### test_ecrecover_success_distinct_signers — combo `kind_eip7702_delegation`

| client | nobs | R² | target_coef (ms) | p-value | 95% CI |
| --- | --- | --- | --- | --- | --- |
| `besu` | 45 | 0.9395 | 0.03636 | 1.00e-03 | [0.03441, 0.03866] |
| `erigon` | 45 | 0.8655 | 0.0235 | 1.00e-03 | [0.02172, 0.02586] |
| `ethrex` | 45 | 0.9809 | 0.01695 | 1.00e-03 | [0.01635, 0.01766] |
| `geth` | 45 | 0.9499 | 0.04567 | 1.00e-03 | [0.04299, 0.04819] |
| `nethermind` | 45 | 0.9154 | 0.02766 | 1.00e-03 | [0.02611, 0.02972] |
| `nimbus` | 45 | 0.8692 | 0.02251 | 1.00e-03 | [0.01925, 0.02506] |
| `reth` | 45 | 0.91 | 0.01279 | 1.00e-03 | [0.01199, 0.01387] |

<details><summary>besu — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.940
Model:                  NNLS                    Adj. R-squared:          0.938
No. Observations:       45                                RMSE:          87.70
Df Residuals:           43                                 MAE:          72.82
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const    572.7067     32.4996       0.001    510.8813    643.1482
       opcount      0.0364      0.0011       0.001      0.0344      0.0387
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_eip7702_delegation__besu__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_eip7702_delegation__besu__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_eip7702_delegation__besu__diagnostics.png)

</details>

<details><summary>erigon — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.866
Model:                  NNLS                    Adj. R-squared:          0.862
No. Observations:       45                                RMSE:          88.04
Df Residuals:           43                                 MAE:          73.34
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const    132.3822     30.6235       0.001     70.6620    192.3129
       opcount      0.0235      0.0010       0.001      0.0217      0.0259
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_eip7702_delegation__erigon__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_eip7702_delegation__erigon__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_eip7702_delegation__erigon__diagnostics.png)

</details>

<details><summary>ethrex — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.981
Model:                  NNLS                    Adj. R-squared:          0.980
No. Observations:       45                                RMSE:          22.46
Df Residuals:           43                                 MAE:          18.31
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const    137.9346      9.3823       0.001    118.6585    156.0263
       opcount      0.0169      0.0003       0.001      0.0164      0.0177
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_eip7702_delegation__ethrex__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_eip7702_delegation__ethrex__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_eip7702_delegation__ethrex__diagnostics.png)

</details>

<details><summary>geth — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.950
Model:                  NNLS                    Adj. R-squared:          0.949
No. Observations:       45                                RMSE:          99.71
Df Residuals:           43                                 MAE:          83.27
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const    253.5595     36.7929       0.001    196.2277    341.3637
       opcount      0.0457      0.0013       0.001      0.0430      0.0482
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_eip7702_delegation__geth__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_eip7702_delegation__geth__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_eip7702_delegation__geth__diagnostics.png)

</details>

<details><summary>nethermind — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.915
Model:                  NNLS                    Adj. R-squared:          0.913
No. Observations:       45                                RMSE:          79.93
Df Residuals:           43                                 MAE:          66.23
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const    249.1040     28.5888       0.001    194.7960    302.7383
       opcount      0.0277      0.0009       0.001      0.0261      0.0297
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_eip7702_delegation__nethermind__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_eip7702_delegation__nethermind__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_eip7702_delegation__nethermind__diagnostics.png)

</details>

<details><summary>nimbus — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.869
Model:                  NNLS                    Adj. R-squared:          0.866
No. Observations:       45                                RMSE:          83.00
Df Residuals:           43                                 MAE:          72.85
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const    420.3325     35.4136       0.001    352.7538    488.5171
       opcount      0.0225      0.0016       0.001      0.0193      0.0251
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_eip7702_delegation__nimbus__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_eip7702_delegation__nimbus__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_eip7702_delegation__nimbus__diagnostics.png)

</details>

<details><summary>reth — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.910
Model:                  NNLS                    Adj. R-squared:          0.908
No. Observations:       45                                RMSE:          38.24
Df Residuals:           43                                 MAE:          33.54
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const    174.0140     14.9763       0.001    141.7522    199.9532
       opcount      0.0128      0.0005       0.001      0.0120      0.0139
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_eip7702_delegation__reth__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_eip7702_delegation__reth__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_eip7702_delegation__reth__diagnostics.png)

</details>

### test_ecrecover_success_distinct_signers — combo `kind_empty_code_absent`

| client | nobs | R² | target_coef (ms) | p-value | 95% CI |
| --- | --- | --- | --- | --- | --- |
| `besu` | 45 | 0.9902 | 0.01927 | 1.00e-03 | [0.01866, 0.01995] |
| `erigon` | 45 | 0.9605 | 0.008838 | 1.00e-03 | [0.008464, 0.00927] |
| `ethrex` | 45 | 0.9638 | 0.01097 | 1.00e-03 | [0.01031, 0.01157] |
| `geth` | 45 | 0.9868 | 0.02436 | 1.00e-03 | [0.0236, 0.02519] |
| `nethermind` | 45 | 0.9869 | 0.01412 | 1.00e-03 | [0.01367, 0.01462] |
| `nimbus` | 45 | 0.9975 | 0.02743 | 1.00e-03 | [0.02694, 0.02778] |
| `reth` | 45 | 0.9824 | 0.01198 | 1.00e-03 | [0.01165, 0.01236] |

<details><summary>besu — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.990
Model:                  NNLS                    Adj. R-squared:          0.990
No. Observations:       45                                RMSE:          18.21
Df Residuals:           43                                 MAE:          15.04
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const    409.4159      9.0419       0.001    389.1110    425.2156
       opcount      0.0193      0.0003       0.001      0.0187      0.0199
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_empty_code_absent__besu__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_empty_code_absent__besu__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_empty_code_absent__besu__diagnostics.png)

</details>

<details><summary>erigon — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.961
Model:                  NNLS                    Adj. R-squared:          0.960
No. Observations:       45                                RMSE:          17.03
Df Residuals:           43                                 MAE:          14.59
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const     38.1494      6.6984       0.001     25.1897     51.5214
       opcount      0.0088      0.0002       0.001      0.0085      0.0093
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_empty_code_absent__erigon__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_empty_code_absent__erigon__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_empty_code_absent__erigon__diagnostics.png)

</details>

<details><summary>ethrex — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.964
Model:                  NNLS                    Adj. R-squared:          0.963
No. Observations:       45                                RMSE:          20.22
Df Residuals:           43                                 MAE:          16.40
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const    114.5240      9.8725       0.001     95.8381    134.7257
       opcount      0.0110      0.0003       0.001      0.0103      0.0116
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_empty_code_absent__ethrex__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_empty_code_absent__ethrex__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_empty_code_absent__ethrex__diagnostics.png)

</details>

<details><summary>geth — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.987
Model:                  NNLS                    Adj. R-squared:          0.987
No. Observations:       45                                RMSE:          26.74
Df Residuals:           43                                 MAE:          21.70
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const     96.6410     10.2916       0.001     78.6316    119.0694
       opcount      0.0244      0.0004       0.001      0.0236      0.0252
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_empty_code_absent__geth__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_empty_code_absent__geth__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_empty_code_absent__geth__diagnostics.png)

</details>

<details><summary>nethermind — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.987
Model:                  NNLS                    Adj. R-squared:          0.987
No. Observations:       45                                RMSE:          15.47
Df Residuals:           43                                 MAE:          12.04
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const     97.2192      6.2208       0.001     83.7580    108.9925
       opcount      0.0141      0.0002       0.001      0.0137      0.0146
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_empty_code_absent__nethermind__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_empty_code_absent__nethermind__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_empty_code_absent__nethermind__diagnostics.png)

</details>

<details><summary>nimbus — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.998
Model:                  NNLS                    Adj. R-squared:          0.997
No. Observations:       45                                RMSE:          12.96
Df Residuals:           43                                 MAE:           9.82
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const    282.7464      4.3986       0.001    275.2859    292.5197
       opcount      0.0274      0.0002       0.001      0.0269      0.0278
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_empty_code_absent__nimbus__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_empty_code_absent__nimbus__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_empty_code_absent__nimbus__diagnostics.png)

</details>

<details><summary>reth — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.982
Model:                  NNLS                    Adj. R-squared:          0.982
No. Observations:       45                                RMSE:          15.27
Df Residuals:           43                                 MAE:          13.09
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const     81.9478      5.4512       0.001     70.5302     91.9710
       opcount      0.0120      0.0002       0.001      0.0117      0.0124
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_empty_code_absent__reth__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_empty_code_absent__reth__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_empty_code_absent__reth__diagnostics.png)

</details>

### test_ecrecover_success_distinct_signers — combo `kind_empty_code_existing`

| client | nobs | R² | target_coef (ms) | p-value | 95% CI |
| --- | --- | --- | --- | --- | --- |
| `besu` | 45 | 0.9912 | 0.02552 | 1.00e-03 | [0.0248, 0.02627] |
| `erigon` | 45 | 0.9799 | 0.01165 | 1.00e-03 | [0.01132, 0.01204] |
| `ethrex` | 45 | 0.9723 | 0.01529 | 1.00e-03 | [0.01459, 0.01601] |
| `geth` | 45 | 0.9891 | 0.0246 | 1.00e-03 | [0.02402, 0.02529] |
| `nethermind` | 45 | 0.9916 | 0.01871 | 1.00e-03 | [0.01831, 0.01918] |
| `nimbus` | 45 | 0.9914 | 0.01623 | 1.00e-03 | [0.01573, 0.0167] |
| `reth` | 45 | 0.9828 | 0.0122 | 1.00e-03 | [0.01182, 0.01258] |

<details><summary>besu — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.991
Model:                  NNLS                    Adj. R-squared:          0.991
No. Observations:       45                                RMSE:          22.85
Df Residuals:           43                                 MAE:          17.42
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const    409.6488      8.5361       0.001    392.7007    425.9100
       opcount      0.0255      0.0004       0.001      0.0248      0.0263
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_empty_code_existing__besu__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_empty_code_existing__besu__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_empty_code_existing__besu__diagnostics.png)

</details>

<details><summary>erigon — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.980
Model:                  NNLS                    Adj. R-squared:          0.979
No. Observations:       45                                RMSE:          15.87
Df Residuals:           43                                 MAE:          12.90
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const     41.3589      5.4055       0.001     30.7172     52.6086
       opcount      0.0116      0.0002       0.001      0.0113      0.0120
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_empty_code_existing__erigon__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_empty_code_existing__erigon__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_empty_code_existing__erigon__diagnostics.png)

</details>

<details><summary>ethrex — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.972
Model:                  NNLS                    Adj. R-squared:          0.972
No. Observations:       45                                RMSE:          24.52
Df Residuals:           43                                 MAE:          19.50
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const    126.0693      9.6610       0.001    107.7029    144.2760
       opcount      0.0153      0.0004       0.001      0.0146      0.0160
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_empty_code_existing__ethrex__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_empty_code_existing__ethrex__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_empty_code_existing__ethrex__diagnostics.png)

</details>

<details><summary>geth — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.989
Model:                  NNLS                    Adj. R-squared:          0.989
No. Observations:       45                                RMSE:          24.59
Df Residuals:           43                                 MAE:          20.10
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const    104.5062      8.8595       0.001     88.7526    123.1903
       opcount      0.0246      0.0003       0.001      0.0240      0.0253
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_empty_code_existing__geth__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_empty_code_existing__geth__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_empty_code_existing__geth__diagnostics.png)

</details>

<details><summary>nethermind — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.992
Model:                  NNLS                    Adj. R-squared:          0.991
No. Observations:       45                                RMSE:          16.42
Df Residuals:           43                                 MAE:          11.95
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const    103.4861      6.1783       0.001     90.9849    115.3023
       opcount      0.0187      0.0002       0.001      0.0183      0.0192
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_empty_code_existing__nethermind__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_empty_code_existing__nethermind__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_empty_code_existing__nethermind__diagnostics.png)

</details>

<details><summary>nimbus — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.991
Model:                  NNLS                    Adj. R-squared:          0.991
No. Observations:       45                                RMSE:          14.36
Df Residuals:           43                                 MAE:          12.62
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const    330.9643      5.9574       0.001    318.9981    342.0182
       opcount      0.0162      0.0002       0.001      0.0157      0.0167
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_empty_code_existing__nimbus__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_empty_code_existing__nimbus__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_empty_code_existing__nimbus__diagnostics.png)

</details>

<details><summary>reth — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.983
Model:                  NNLS                    Adj. R-squared:          0.982
No. Observations:       45                                RMSE:          15.32
Df Residuals:           43                                 MAE:          12.41
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const     75.9568      5.2344       0.001     64.9999     85.7286
       opcount      0.0122      0.0002       0.001      0.0118      0.0126
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_empty_code_existing__reth__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_empty_code_existing__reth__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_empty_code_existing__reth__diagnostics.png)

</details>

### test_ecrecover_success_distinct_signers — combo `kind_max_size_code`

| client | nobs | R² | target_coef (ms) | p-value | 95% CI |
| --- | --- | --- | --- | --- | --- |
| `besu` | 45 | 0.9493 | 0.04092 | 1.00e-03 | [0.03905, 0.04311] |
| `erigon` | 45 | 0.9023 | 0.03459 | 1.00e-03 | [0.03231, 0.03724] |
| `ethrex` | 45 | 0.976 | 0.02324 | 1.00e-03 | [0.02216, 0.02443] |
| `geth` | 45 | 0.9153 | 0.05803 | 1.00e-03 | [0.05388, 0.06343] |
| `nethermind` | 45 | 0.9119 | 0.04043 | 1.00e-03 | [0.03811, 0.04359] |
| `nimbus` | 45 | 0.9124 | 0.02768 | 1.00e-03 | [0.02438, 0.03028] |
| `reth` | 45 | 0.8297 | 0.06315 | 1.00e-03 | [0.05745, 0.07004] |

<details><summary>besu — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.949
Model:                  NNLS                    Adj. R-squared:          0.948
No. Observations:       45                                RMSE:          89.90
Df Residuals:           43                                 MAE:          71.00
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const    545.6565     31.5893       0.001    487.1524    612.2569
       opcount      0.0409      0.0010       0.001      0.0390      0.0431
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_max_size_code__besu__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_max_size_code__besu__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_max_size_code__besu__diagnostics.png)

</details>

<details><summary>erigon — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.902
Model:                  NNLS                    Adj. R-squared:          0.900
No. Observations:       45                                RMSE:         108.20
Df Residuals:           43                                 MAE:          90.17
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const    111.0539     36.4236       0.001     47.1704    186.7308
       opcount      0.0346      0.0012       0.001      0.0323      0.0372
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_max_size_code__erigon__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_max_size_code__erigon__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_max_size_code__erigon__diagnostics.png)

</details>

<details><summary>ethrex — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.976
Model:                  NNLS                    Adj. R-squared:          0.975
No. Observations:       45                                RMSE:          34.67
Df Residuals:           43                                 MAE:          28.82
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const    155.5464     14.6561       0.001    125.9337    185.3094
       opcount      0.0232      0.0006       0.001      0.0222      0.0244
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_max_size_code__ethrex__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_max_size_code__ethrex__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_max_size_code__ethrex__diagnostics.png)

</details>

<details><summary>geth — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.915
Model:                  NNLS                    Adj. R-squared:          0.913
No. Observations:       45                                RMSE:         167.75
Df Residuals:           43                                 MAE:         146.35
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const    481.5329     61.0687       0.001    364.8302    618.0571
       opcount      0.0580      0.0024       0.001      0.0539      0.0634
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_max_size_code__geth__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_max_size_code__geth__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_max_size_code__geth__diagnostics.png)

</details>

<details><summary>nethermind — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.912
Model:                  NNLS                    Adj. R-squared:          0.910
No. Observations:       45                                RMSE:         119.44
Df Residuals:           43                                 MAE:         100.69
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const    238.4191     40.2089       0.001    158.7664    317.5235
       opcount      0.0404      0.0014       0.001      0.0381      0.0436
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_max_size_code__nethermind__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_max_size_code__nethermind__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_max_size_code__nethermind__diagnostics.png)

</details>

<details><summary>nimbus — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.912
Model:                  NNLS                    Adj. R-squared:          0.910
No. Observations:       45                                RMSE:          81.54
Df Residuals:           43                                 MAE:          74.49
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const    373.0501     35.6273       0.001    297.1910    442.2084
       opcount      0.0277      0.0015       0.001      0.0244      0.0303
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_max_size_code__nimbus__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_max_size_code__nimbus__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_max_size_code__nimbus__diagnostics.png)

</details>

<details><summary>reth — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.830
Model:                  NNLS                    Adj. R-squared:          0.826
No. Observations:       45                                RMSE:         271.97
Df Residuals:           43                                 MAE:         223.58
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const    612.3119     93.1458       0.001    432.3608    804.1829
       opcount      0.0632      0.0030       0.001      0.0575      0.0700
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_max_size_code__reth__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_max_size_code__reth__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_max_size_code__reth__diagnostics.png)

</details>

### test_ecrecover_success_distinct_signers — combo `kind_small_code`

| client | nobs | R² | target_coef (ms) | p-value | 95% CI |
| --- | --- | --- | --- | --- | --- |
| `besu` | 45 | 0.9925 | 0.02573 | 1.00e-03 | [0.02503, 0.02651] |
| `erigon` | 45 | 0.9818 | 0.01195 | 1.00e-03 | [0.01159, 0.01235] |
| `ethrex` | 45 | 0.971 | 0.01549 | 1.00e-03 | [0.01478, 0.0162] |
| `geth` | 45 | 0.9891 | 0.02552 | 1.00e-03 | [0.02478, 0.02643] |
| `nethermind` | 45 | 0.9943 | 0.01953 | 1.00e-03 | [0.01916, 0.02001] |
| `nimbus` | 45 | 0.994 | 0.01704 | 1.00e-03 | [0.01657, 0.01749] |
| `reth` | 45 | 0.9788 | 0.0121 | 1.00e-03 | [0.01177, 0.01247] |

<details><summary>besu — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.993
Model:                  NNLS                    Adj. R-squared:          0.992
No. Observations:       45                                RMSE:          21.19
Df Residuals:           43                                 MAE:          16.68
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const    414.2579      9.2084       0.001    395.1584    430.8211
       opcount      0.0257      0.0004       0.001      0.0250      0.0265
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_small_code__besu__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_small_code__besu__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_small_code__besu__diagnostics.png)

</details>

<details><summary>erigon — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.982
Model:                  NNLS                    Adj. R-squared:          0.981
No. Observations:       45                                RMSE:          15.45
Df Residuals:           43                                 MAE:          12.31
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const     41.7915      5.4016       0.001     31.6202     53.3706
       opcount      0.0119      0.0002       0.001      0.0116      0.0123
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_small_code__erigon__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_small_code__erigon__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_small_code__erigon__diagnostics.png)

</details>

<details><summary>ethrex — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.971
Model:                  NNLS                    Adj. R-squared:          0.970
No. Observations:       45                                RMSE:          25.44
Df Residuals:           43                                 MAE:          21.00
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const    123.9234     10.3026       0.001    103.4196    143.7799
       opcount      0.0155      0.0004       0.001      0.0148      0.0162
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_small_code__ethrex__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_small_code__ethrex__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_small_code__ethrex__diagnostics.png)

</details>

<details><summary>geth — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.989
Model:                  NNLS                    Adj. R-squared:          0.989
No. Observations:       45                                RMSE:          25.41
Df Residuals:           43                                 MAE:          19.87
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const     92.3180     10.5703       0.001     72.0013    112.5739
       opcount      0.0255      0.0004       0.001      0.0248      0.0264
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_small_code__geth__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_small_code__geth__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_small_code__geth__diagnostics.png)

</details>

<details><summary>nethermind — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.994
Model:                  NNLS                    Adj. R-squared:          0.994
No. Observations:       45                                RMSE:          14.10
Df Residuals:           43                                 MAE:          11.17
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const    110.2603      5.0549       0.001     99.5633    119.2056
       opcount      0.0195      0.0002       0.001      0.0192      0.0200
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_small_code__nethermind__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_small_code__nethermind__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_small_code__nethermind__diagnostics.png)

</details>

<details><summary>nimbus — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.994
Model:                  NNLS                    Adj. R-squared:          0.994
No. Observations:       45                                RMSE:          12.56
Df Residuals:           43                                 MAE:          10.49
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const    327.2707      5.9378       0.001    315.0009    338.5248
       opcount      0.0170      0.0002       0.001      0.0166      0.0175
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_small_code__nimbus__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_small_code__nimbus__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_small_code__nimbus__diagnostics.png)

</details>

<details><summary>reth — NNLS regression summary</summary>

```
==============================================================================
                           NNLS Regression Results                            
==============================================================================
Dep. Variable:          test_runtime_ms              R-squared:          0.979
Model:                  NNLS                    Adj. R-squared:          0.978
No. Observations:       45                                RMSE:          16.94
Df Residuals:           43                                 MAE:          13.34
Df Model:               1      
==============================================================================
                      coef     std err     P-value      [0.025      0.975]
------------------------------------------------------------------------------
         const     81.4501      5.3104       0.001     70.6410     91.6876
       opcount      0.0121      0.0002       0.001      0.0118      0.0125
==============================================================================
Notes: Non-negative least squares with bootstrap inference (1000 iterations)
==============================================================================
```

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_small_code__reth__regression.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_small_code__reth__bootstrap.png)

![](figs/runtime/ECRECOVER__test_ecrecover_success_distinct_signers__kind_small_code__reth__diagnostics.png)

</details>
