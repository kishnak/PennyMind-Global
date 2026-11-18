import yfinance as yf
def history(symbol, period="1y", interval="1d"):
    # Convenience adapter only; validate licensing and accuracy before production use.
    return yf.Ticker(symbol).history(period=period, interval=interval, auto_adjust=True)
