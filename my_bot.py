import time
import pandas as pd
import datetime
import random
from settrade_v2.market import MarketData
from settrade_v2.user import Investor

# ==========================================
# 1. ส่วนตั้งค่า (CONFIG)
# ==========================================
IS_SIMULATION = True 
SYMBOLS = ["AOT", "PTT", "KBANK"] 
TIMEFRAME = "1m"
QTY = 100

# ตัวแปรจำลองพอร์ต (สำหรับ Simulation เท่านั้น)
# เก็บว่าเราถือหุ้นอะไรอยู่บ้าง เช่น {'AOT': 100, 'PTT': 0}
SIM_PORTFOLIO = {symbol: 0 for symbol in SYMBOLS} 

APP_ID = "YOUR_APP_ID"
APP_SECRET = "YOUR_APP_SECRET"
APP_CODE = "SANDBOX"
BROKER_ID = "SANDBOX"

# ==========================================
# 2. เชื่อมต่อ (CONNECTION)
# ==========================================
def connect_api():
    if IS_SIMULATION:
        print("🟡 [SIMULATION] Mock Connection Successful")
        return None
    
    try:
        investor = Investor(
            app_id=APP_ID,
            app_secret=APP_SECRET,
            broker_id=BROKER_ID,
            app_code=APP_CODE,
            is_auto_queue=False
        )
        print("🟢 [REAL] Connected to Settrade Sandbox")
        return investor
    except Exception as e:
        print(f"🔴 Connection Error: {e}")
        return None

# ==========================================
# 3. เช็คของในพอร์ต (PORTFOLIO CHECKER) **ของใหม่**
# ==========================================
def get_current_qty(investor, symbol):
    """ฟังก์ชันเช็คว่าตอนนี้เรามีหุ้นตัวนี้กี่หุ้น"""
    if IS_SIMULATION:
        # อ่านค่าจากตัวแปรจำลอง
        qty = SIM_PORTFOLIO.get(symbol, 0)
        return qty

    # --- โหมดของจริง ---
    try:
        # ถ้าเทรดหุ้นใช้ .Equity(), ถ้า TFEX ใช้ .Derivatives()
        equity = investor.Equity() 
        portfolio = equity.get_portfolio() # ดึงพอร์ตทั้งหมด
        
        # วนหาหุ้นที่เราต้องการเช็ค
        for item in portfolio['data']:
            if item['symbol'] == symbol:
                return item['actualVolume'] # หรือ 'amount' แล้วแต่ประเภทบัญชี
        
        # ถ้าหาไม่เจอ แปลว่าไม่มีหุ้นตัวนี้
        return 0
        
    except Exception as e:
        print(f"      ❌ Check Portfolio Error: {e}")
        return 0

# ==========================================
# 4. ดึงข้อมูลตลาด (MARKET DATA)
# ==========================================
def get_market_data(investor, symbol):
    if IS_SIMULATION:
        # สร้างกราฟจำลอง
        data = {
            'close': [random.uniform(58, 62) for _ in range(20)] # สุ่มราคา 20 แท่ง
        }
        df = pd.DataFrame(data)
        current_price = data['close'][-1]
        return df, current_price

    market = investor.MarketData()
    candles = market.get_candles(symbol, interval=TIMEFRAME, limit=20)
    df = pd.DataFrame(candles['candles'])
    df['close'] = df['close'].astype(float)
    current_price = market.get_quote_symbol(symbol)['last']
    return df, current_price

# ==========================================
# 5. สมอง/กลยุทธ์ (LOGIC)
# ==========================================
def check_signal(df, current_price):
    sma_5 = df['close'].rolling(window=5).mean().iloc[-1]
    
    # Logic ง่ายๆ: ราคาเหนือเส้นเฉลี่ย = ซื้อ
    if current_price > sma_5:
        return "BUY", sma_5
    elif current_price < sma_5:
        return "SELL", sma_5
    else:
        return "WAIT", sma_5

# ==========================================
# 6. ส่งคำสั่ง (EXECUTION)
# ==========================================
def place_order(investor, side, symbol, qty):
    if IS_SIMULATION:
        print(f"      🚀 [SIMULATION] Sending Order: {side} {symbol} {qty} shares")
        # อัปเดตพอร์ตจำลอง
        if side == "Buy":
            SIM_PORTFOLIO[symbol] += qty
        elif side == "Sell":
            SIM_PORTFOLIO[symbol] -= qty
            if SIM_PORTFOLIO[symbol] < 0: SIM_PORTFOLIO[symbol] = 0
        return

    try:
        equity = investor.Equity()
        # ส่งคำสั่งจริง (ระวัง! ตรวจสอบ pin code หรือ logic ให้ดี)
        equity.place_order(
            symbol=symbol,
            side=side,
            price_type="MP", # Market Price (ราคาตลาด)
            vol=qty
        )
        print(f"      🚀 [REAL] Order Sent: {side} {symbol}")
    except Exception as e:
        print(f"      ❌ Order Failed: {e}")

# ==========================================
# MAIN LOOP
# ==========================================
def run_bot():
    print(f"🤖 Bot Started... Watching: {SYMBOLS}")
    investor = connect_api()
    
    while True:
        print(f"\n⏰ {datetime.datetime.now().strftime('%H:%M:%S')} - Starting Scan...")
        
        for symbol in SYMBOLS:
            print(f"   🔎 Checking: {symbol}")
            
            # 1. เช็คของในมือ (สำคัญมาก!)
            current_qty = get_current_qty(investor, symbol)
            
            # 2. ดึงราคาและเช็คสัญญาณ
            df, price = get_market_data(investor, symbol)
            signal, indicator = check_signal(df, price)
            
            print(f"      📊 Price: {price:.2f} | SMA: {indicator:.2f} | 🎒 Held: {current_qty}")
            
            # 3. ตัดสินใจ (ใส่ Logic กันซื้อซ้ำ/ขายลม ตรงนี้)
            if signal == "BUY":
                if current_qty == 0:  # <--- ถ้าไม่มีของ ค่อยซื้อ
                    print(f"      ✅ BUY SIGNAL -> Buying...")
                    place_order(investor, "Buy", symbol, QTY)
                else:
                    print(f"      ⚠️ Buy Signal ignored (Already have stocks)")
            
            elif signal == "SELL":
                if current_qty > 0:   # <--- ถ้ามีของ ค่อยขาย
                    print(f"      🔻 SELL SIGNAL -> Selling...")
                    place_order(investor, "Sell", symbol, QTY) # หรือขายหมด current_qty
                else:
                    print(f"      ⚠️ Sell Signal ignored (No stocks to sell)")
            
            time.sleep(1) # พักนิดนึงกัน API ค้าง

        print("🏁 Scan Finished. Waiting 10 seconds...")
        time.sleep(10)

if __name__ == "__main__":
    run_bot()