import numpy as np
import matplotlib.pyplot as plt
TOTAL_BUDGET_PERCENT = 100
speed_levels = [10, 20, 30, 40, 50, 60]

def research(x):
    return 200000 * np.log(1 + x) / np.log(101)

def scale(x):
    return 7 * (x / 100)

def speed(x):
    return 0.1 + 0.8 * (x / 100)

def compute_pnl(r, s, sp):
    R = research(r)
    S = scale(s)
    SP = speed(sp)
    cost = (r + s + sp) / 100 * 50000
    return R * S * SP - cost
vals = np.arange(0, TOTAL_BUDGET_PERCENT + 1, 2)
for sp in speed_levels:
    grid = []
    for r in vals:
        row = []
        for s in vals:
            if r + s + sp <= TOTAL_BUDGET_PERCENT:
                pnl = compute_pnl(r, s, sp)
            else:
                pnl = np.nan
            row.append(pnl)
        grid.append(row)
    grid = np.array(grid)
    plt.figure()
    plt.imshow(grid, origin='lower', aspect='auto')
    plt.title(f'PnL Heatmap (Speed = {sp}%)')
    plt.xlabel('Scale %')
    plt.ylabel('Research %')
    plt.colorbar(label='PnL')
plt.show()