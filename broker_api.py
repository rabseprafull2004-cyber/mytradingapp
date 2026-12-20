import calendar
import datetime
import random
from fyers_apiv3 import fyersModel

class BrokerConnector:

  def __init__(self, mode="PAPER", client_id="", access_token=""):
    self.mode = mode
    self.client_id = client_id
    self.access_token = access_token
    self.fyers = None
    if self.client_id and self.access_token:
      self.fyers = fyersModel.FyersModel(
          client_id=self.client_id,
          is_async=False,
          token=self.access_token,
          log_path="",
      )

  def _get_expiry_date(self, index):
    today = datetime.date.today()
    target_weekday = 1 if index == "NIFTY" else 3
    days_ahead = target_weekday - today.weekday()
    if days_ahead < 0:
      days_ahead += 7
    return today + datetime.timedelta(days=days_ahead)

  def get_current_expiry(self, index):
    return self._get_expiry_date(index).strftime("%d %b %Y")

  def get_fyers_option_symbol(self, index, strike, opt_type):
    exp = self._get_expiry_date(index)
    target_weekday = 1 if index == "NIFTY" else 3
    yy = exp.strftime("%y")
    exch = "NSE" if index == "NIFTY" else "BSE"

    last_day = calendar.monthrange(exp.year, exp.month)[1]
    last_date = datetime.date(exp.year, exp.month, last_day)
    last_target_day = last_date - datetime.timedelta(
        days=(last_date.weekday() - target_weekday) % 7
    )

    if exp == last_target_day:
      mmm = exp.strftime("%b").upper()
      return f"{exch}:{index}{yy}{mmm}{int(strike)}{opt_type}"

    month_codes = {
        1: "1",
        2: "2",
        3: "3",
        4: "4",
        5: "5",
        6: "6",
        7: "7",
        8: "8",
        9: "9",
        10: "O",
        11: "N",
        12: "D",
    }
    return f"{exch}:{index}{yy}{month_codes[exp.month]}{exp.strftime('%d')}{int(strike)}{opt_type}"

  def get_next_spot_prices(self, current_spots):
    if self.fyers:
      try:
        res = self.fyers.quotes(
            data={"symbols": "NSE:NIFTY50-INDEX,BSE:SENSEX-INDEX"}
        )
        if res.get("s") == "ok":
          for item in res["d"]:
            if "NIFTY50" in item["n"]:
              current_spots["NIFTY"] = round(float(item["v"]["lp"]), 2)
            elif "SENSEX" in item["n"]:
              current_spots["SENSEX"] = round(float(item["v"]["lp"]), 2)
        return current_spots
      except Exception:
        return current_spots
    return {
        "NIFTY": round(current_spots["NIFTY"] + random.uniform(-12, 12), 2),
        "SENSEX": round(current_spots["SENSEX"] + random.uniform(-35, 35), 2),
    }

  def get_bulk_option_ltps(self, index, spot, strike_pairs):
    ltp_map = {}
    if self.fyers and strike_pairs:
      try:
        syms = [
            self.get_fyers_option_symbol(index, st_p, opt_t)
            for st_p, opt_t in strike_pairs
        ]
        res = self.fyers.quotes(data={"symbols": ",".join(set(syms))})
        if res.get("s") == "ok" and res.get("d"):
          raw_map = {
              item["n"]: float(item["v"]["lp"])
              for item in res["d"]
              if float(item["v"]["lp"]) > 0
          }
          for st_p, opt_t in strike_pairs:
            s = self.get_fyers_option_symbol(index, st_p, opt_t)
            if s in raw_map:
              ltp_map[(st_p, opt_t)] = round(raw_map[s], 2)
      except Exception:
        pass

    for st_p, opt_t in strike_pairs:
      if (st_p, opt_t) not in ltp_map:
        diff = (spot - st_p) if opt_t == "CE" else (st_p - spot)
        intrinsic = max(0, diff)
        time_val = max(
            8.0, (130 if index == "NIFTY" else 340) - abs(spot - st_p) * 0.35
        )
        ltp_map[(st_p, opt_t)] = round(
            intrinsic + time_val + random.uniform(-1.5, 1.5), 2
        )
    return ltp_map

  def place_market_order(
      self, index, expiry, strike, opt_type, lots, lot_qty, price
  ):
    total_qty = lots * lot_qty
    sym = self.get_fyers_option_symbol(index, strike, opt_type)
    now_str = datetime.datetime.now().strftime("%H:%M:%S")

    if self.mode == "REAL" and self.fyers:
      order_data = {
          "symbol": sym,
          "qty": total_qty,
          "type": 2,
          "side": 1,
          "productType": "INTRADAY",
          "limitPrice": 0,
          "stopPrice": 0,
          "validity": "DAY",
          "disclosedQty": 0,
          "offlineOrder": False,
      }
      res = self.fyers.place_order(data=order_data)
      if res.get("s") == "ok":
        return {
            "status": "SUCCESS",
            "order_id": res.get("id"),
            "symbol": f"{index} {strike} {opt_type}",
            "fyers_sym": sym,
            "strike": strike,
            "opt_type": opt_type,
            "qty": total_qty,
            "entry_price": price,
            "time": now_str,
        }
      return {
          "status": "FAILED",
          "message": res.get("message", "Order Rejected by FYERS"),
      }

    return {
        "status": "SUCCESS",
        "order_id": f"PPR-{random.randint(10000, 99999)}",
        "symbol": f"{index} {strike} {opt_type}",
        "fyers_sym": sym,
        "strike": strike,
        "opt_type": opt_type,
        "qty": total_qty,
        "entry_price": price,
        "time": now_str,
    }

  def exit_market_order(self, order_id, symbol, qty, exit_price, fyers_sym=""):
    if self.mode == "REAL" and self.fyers and fyers_sym:
      exit_data = {
          "symbol": fyers_sym,
          "qty": qty,
          "type": 2,
          "side": -1,
          "productType": "INTRADAY",
          "limitPrice": 0,
          "stopPrice": 0,
          "validity": "DAY",
          "disclosedQty": 0,
          "offlineOrder": False,
      }
      res = self.fyers.place_order(data=exit_data)
      if res.get("s") != "ok":
        return {
            "status": "FAILED",
            "message": res.get("message", "Exit Failed"),
        }
    return {"status": "CLOSED", "exit_price": exit_price}
