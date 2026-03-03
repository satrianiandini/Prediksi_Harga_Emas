import yfinance as yf

def get_gold_realtime_idr():
    try:
        gold = yf.Ticker("GC=F")      
        usd = yf.Ticker("USDIDR=X")

        gold_df = gold.history(period="5d", interval="5m")
        usd_df = usd.history(period="5d", interval="5m")

        if gold_df.empty or usd_df.empty:
            return None

        gold_usd_ounce = float(gold_df["Close"].iloc[-1])
        usd_idr = float(usd_df["Close"].iloc[-1])

        
        TROY_OUNCE_TO_GRAM = 31.1034768 
        gold_idr = (gold_usd_ounce * usd_idr) / TROY_OUNCE_TO_GRAM

        return {
            "gold_idr": round(gold_idr, 2),
            "timestamp": gold_df.index[-1].strftime("%Y-%m-%d %H:%M")
        }

    except Exception as e:
        print("REALTIME ERROR:", e)
        return None
