# TradeMind Evaluation Report

**Strategies compared:** PPO, SAC, buy_and_hold, ma_crossover
**Seeds:** 2
**Train/Val/Test split:** 60%/20%/20%
**Timesteps per agent:** 256
**Fee rate:** 0.0010
**Slippage rate:** 0.0005
**All results net of fees and slippage. Test split is out-of-sample.**

## Metrics (mean ± std across seeds)

| Strategy | TOTAL RETURN | SHARPE | SORTINO | MAX DRAWDOWN | VOLATILITY | CALMAR |
|----------|----------|----------|----------|----------|----------|----------|
| PPO | -0.0029 ± +0.0023 | -3.0459 ± 1.3156 | -4.4092 ± 0.6784 | 0.0038 ± 0.0027 | 0.0051 ± 0.0026 | -4.5536 ± 0.6018 |
| SAC | +0.0018 ± +0.0063 | 0.8442 ± 2.9489 | 2.5309 ± 6.4788 | 0.0049 ± 0.0026 | 0.0137 ± 0.0001 | 9.4885 ± 13.2666 |
| buy_and_hold | -0.1423 ± +0.0000 | -4.1391 ± 0.0000 | -7.1685 ± 0.0000 | 0.1537 ± 0.0000 | 0.2397 ± 0.0000 | -4.0946 ± 0.0000 |
| ma_crossover | -0.0449 ± +0.0000 | -1.8785 ± 0.0000 | -2.5570 ± 0.0000 | 0.0560 ± 0.0000 | 0.1580 ± 0.0000 | -4.5847 ± 0.0000 |

## Trade Statistics

| Strategy | N Trades (mean) |
|----------|----------------|
| PPO | 40.0 |
| SAC | 40.0 |
| buy_and_hold | 40.0 |
| ma_crossover | 40.0 |

## Equity Curves

![Equity Curves](equity_curves.png)


## Per-Strategy Detail

### PPO

| Metric | Mean | Std |
|--------|------|-----|
| annual_return | -0.018785 | 0.014441 |
| calmar | -4.5536 | 0.6018 |
| max_drawdown | 0.0038 | 0.0027 |
| n_bars | 40.000000 | 0.000000 |
| sharpe | -3.0459 | 1.3156 |
| sortino | -4.4092 | 0.6784 |
| total_return | -0.0029 | +0.0023 |
| volatility | 0.0051 | 0.0026 |

### SAC

| Metric | Mean | Std |
|--------|------|-----|
| annual_return | 0.012246 | 0.040787 |
| calmar | 9.4885 | 13.2666 |
| max_drawdown | 0.0049 | 0.0026 |
| n_bars | 40.000000 | 0.000000 |
| sharpe | 0.8442 | 2.9489 |
| sortino | 2.5309 | 6.4788 |
| total_return | +0.0018 | +0.0063 |
| volatility | 0.0137 | 0.0001 |

### buy_and_hold

| Metric | Mean | Std |
|--------|------|-----|
| annual_return | -0.629220 | 0.000000 |
| calmar | -4.0946 | 0.0000 |
| max_drawdown | 0.1537 | 0.0000 |
| n_bars | 40.000000 | 0.000000 |
| sharpe | -4.1391 | 0.0000 |
| sortino | -7.1685 | 0.0000 |
| total_return | -0.1423 | +0.0000 |
| volatility | 0.2397 | 0.0000 |

### ma_crossover

| Metric | Mean | Std |
|--------|------|-----|
| annual_return | -0.256834 | 0.000000 |
| calmar | -4.5847 | 0.0000 |
| max_drawdown | 0.0560 | 0.0000 |
| n_bars | 40.000000 | 0.000000 |
| sharpe | -1.8785 | 0.0000 |
| sortino | -2.5570 | 0.0000 |
| total_return | -0.0449 | +0.0000 |
| volatility | 0.1580 | 0.0000 |
