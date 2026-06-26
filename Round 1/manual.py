from dataclasses import dataclass

@dataclass(frozen=True)
class Order:
    side: str
    price: int
    qty: int
    time: int
    owner: str = 'other'

def clearing_price(bids, asks):
    prices = sorted({o.price for o in bids + asks})
    best_price = None
    best_volume = -1
    for c in prices:
        demand = sum((o.qty for o in bids if o.price >= c))
        supply = sum((o.qty for o in asks if o.price <= c))
        volume = min(demand, supply)
        if volume > best_volume or (volume == best_volume and (best_price is None or c > best_price)):
            best_volume = volume
            best_price = c
    return (best_price, best_volume)

def execute_buy_auction(bids, asks, my_price, my_qty):
    my_time = max((o.time for o in bids + asks), default=0) + 1
    my_order = Order('buy', my_price, my_qty, my_time, 'me')
    all_bids = bids + [my_order]
    c, traded = clearing_price(all_bids, asks)
    demand_queue = sorted([o for o in all_bids if o.price >= c], key=lambda o: (-o.price, o.time))
    supply = sum((o.qty for o in asks if o.price <= c))
    my_fill = 0
    for o in demand_queue:
        take = min(o.qty, supply)
        if o.owner == 'me':
            my_fill += take
        supply -= take
        if supply == 0:
            break
    return (c, traded, my_fill)

def pnl_for_buy(bids, asks, my_price, my_qty, buyback_price, fee_per_unit):
    c, traded, fill = execute_buy_auction(bids, asks, my_price, my_qty)
    pnl = fill * (buyback_price - c - fee_per_unit)
    return (c, fill, pnl)

def search_best_buy(bids, asks, buyback_price, fee_per_unit):
    max_price = max((o.price for o in bids + asks)) + 1
    max_qty = sum((o.qty for o in asks))
    best = None
    for p in range(1, max_price + 1):
        for q in range(1, max_qty + 1):
            c, fill, pnl = pnl_for_buy(bids, asks, p, q, buyback_price, fee_per_unit)
            if best is None or pnl > best['pnl']:
                best = {'limit_price': p, 'qty': q, 'clearing_price': c, 'filled_qty': fill, 'pnl': pnl}
    return best
dry_bids = [Order('buy', 30, 30000, 0), Order('buy', 29, 5000, 1), Order('buy', 28, 12000, 2), Order('buy', 27, 28000, 3)]
dry_asks = [Order('sell', 28, 40000, 0), Order('sell', 31, 20000, 1), Order('sell', 32, 20000, 2), Order('sell', 33, 30000, 3)]
ember_bids = [Order('buy', 20, 43000, 0), Order('buy', 19, 17000, 1), Order('buy', 18, 6000, 2), Order('buy', 17, 5000, 3), Order('buy', 16, 10000, 4), Order('buy', 15, 5000, 5), Order('buy', 14, 10000, 6), Order('buy', 13, 7000, 7)]
ember_asks = [Order('sell', 12, 20000, 0), Order('sell', 13, 25000, 1), Order('sell', 14, 35000, 2), Order('sell', 15, 6000, 3), Order('sell', 16, 5000, 4), Order('sell', 17, 0, 5), Order('sell', 18, 10000, 6), Order('sell', 19, 12000, 7)]
DRYLAND_BUYBACK = 30
DRYLAND_FEE = 0.05
EMBER_BUYBACK = 20
EMBER_FEE = 0.1
dry_c, dry_fill, dry_pnl = pnl_for_buy(dry_bids, dry_asks, 30, 9000, DRYLAND_BUYBACK, DRYLAND_FEE)
ember_c, ember_fill, ember_pnl = pnl_for_buy(ember_bids, ember_asks, 20, 40000, EMBER_BUYBACK, EMBER_FEE)
print('Dryland Flax:')
print('  order: BUY 9000 @ 30')
print('  clearing price:', dry_c)
print('  filled qty:', dry_fill)
print('  pnl:', round(dry_pnl, 2))
print('\nEmber Mushroom:')
print('  order: BUY 40000 @ 20')
print('  clearing price:', ember_c)
print('  filled qty:', ember_fill)
print('  pnl:', round(ember_pnl, 2))
print('\nTotal pnl:', round(dry_pnl + ember_pnl, 2))