import datetime
import random

class BrokerConnector:
    def __init__(self, mode="PAPER"):
        self.mode = mode  # "PAPER" किंवा "REAL"
        self.client_id = "YOUR_CLIENT_ID"
        self.access_token = "YOUR_ACCESS_TOKEN"

    def get_current_expiry(self, index):
        today = datetime.date.today()
        target_weekday = 1 if index == "NIFTY" else 3
        days_ahead = target_weekday - today.weekday()
        if days_ahead < 0:
            days_ahead += 7
        expiry_date = today + datetime.timedelta(days=days_ahead)
        return expiry_date.strftime("%d %b %Y")

    def get_next_spot_prices(self, current_spots):
        if self.mode == "PAPER":
            nifty_move = random.uniform(-18, 18)
            sensex_move = random.uniform(-55, 55)
            return {
                "NIFTY": round(current_spots["NIFTY"] + nifty_move, 2),
                "SENSEX": round(current_spots["SENSEX"] + sensex_move, 2)
            }
        else:
            return current_spots

    def get_option_ltp(self, index, spot, strike, opt_type):
        if self.mode == "PAPER":
            diff = (spot - strike) if opt_type == "CE" else (strike - spot)
            intrinsic = max(0, diff)
            time_val = max(8.0, (130 if index == "NIFTY" else 340) - abs(spot - strike) * 0.35)
            return round(intrinsic + time_val + random.uniform(-1.5, 1.5), 2)
        else:
            return 100.0

    def place_market_order(self, index, expiry, strike, opt_type, lots, lot_qty, price):
        total_qty = lots * lot_qty
        if self.mode == "PAPER":
            return {
                "status": "SUCCESS",
                "order_id": f"PPR-{random.randint(10000, 99999)}",
                "symbol": f"{index} {strike} {opt_type}",
                "strike": strike,
                "opt_type": opt_type,
                "qty": total_qty,
                "entry_price": price,
                "time": datetime.datetime.now().strftime("%H:%M:%S")
            }
        else:
            return {"status": "SUCCESS", "order_id": "REAL-001", "symbol": f"{index} {strike} {opt_type}", "strike": strike, "opt_type": opt_type, "qty": total_qty, "entry_price": price, "time": datetime.datetime.now().strftime("%H:%M:%S")}

    def exit_market_order(self, order_id, symbol, qty, exit_price):
        if self.mode == "PAPER":
            return {"status": "CLOSED", "exit_price": exit_price}
        else:
            return {"status": "CLOSED", "exit_price": exit_price}
