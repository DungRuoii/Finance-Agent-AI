# mcp_servers/stock_info/vnstock_handler.py
import logging
from vnstock import Vnstock  # ← SỬA: vnstock3 thay vì vnstock
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)


class VnStockHandler:
    """Handler for VnStock API operations"""

    def __init__(self, source: str = 'VCI'):
        """
        Initialize VnStock handler
        Args:
            source: Data source ('VCI', 'TCBS', 'MSN')
        """
        self.source = source
        logger.info(f"Initializing VnStock Handler...")
        logger.info(f"✅ VnStockHandler initialized successfully")

    def get_stock_info(self, symbol: str) -> dict:
        """Lấy thông tin cổ phiếu theo mã"""
        try:
            symbol = symbol.upper()

            # ✅ Tạo Vnstock instance cho mỗi request
            stock = Vnstock().stock(symbol=symbol, source=self.source)

            # Lấy giá gần nhất
            try:
                # Lấy 30 ngày gần nhất
                end_date = datetime.now().strftime('%Y-%m-%d')
                start_date = (datetime.now() - timedelta(days=30)).strftime('%Y-%m-%d')

                price_data = stock.quote.history(symbol=symbol, start=start_date, end=end_date)

                if price_data.empty:
                    return {
                        "error": "No price data available",
                        "symbol": symbol,
                        "message": f"Không có dữ liệu giá cho mã {symbol}"
                    }

                latest_price = float(price_data['close'].iloc[-1])

            except Exception as e:
                print(f"Error getting price: {e}")
                return {
                    "error": str(e),
                    "symbol": symbol,
                    "message": f"Lỗi khi lấy giá: {str(e)}"
                }

            # ============ SỬA TỪ ĐÂY ============
            # Lấy thông tin công ty
            company_name = symbol  # Khởi tạo mặc định
            exchange = "N/A"  # Khởi tạo mặc định

            try:
                listing = Vnstock().stock(symbol=symbol, source=self.source).listing

                # Thử tất cả exchanges
                company_data = None  # ← Khởi tạo
                for exch in ['HOSE', 'HNX', 'UPCOM']:
                    try:
                        company_info = listing.symbols_by_group(exch)
                        if 'ticker' in company_info.columns:
                            matched = company_info[company_info['ticker'] == symbol]
                            if not matched.empty:
                                company_data = matched
                                break
                    except:
                        continue

                # Lấy thông tin nếu tìm thấy
                if company_data is not None and not company_data.empty:
                    company_name = company_data['organ_name'].iloc[0]
                    exchange = company_data['exchange'].iloc[0]

            except Exception as e:
                print(f"Error getting company info: {e}")
            # ============ ĐẾN ĐÂY ============

            return {
                "symbol": symbol,
                "company_name": company_name,
                "exchange": exchange,
                "current_price": latest_price,
                "price_in_vnd": int(latest_price * 1000),
                "price_display": f"{int(latest_price * 1000):,} VNĐ",
                "timestamp": datetime.now().isoformat()
            }

        except Exception as e:
            import traceback
            error_detail = traceback.format_exc()
            print(f"ERROR in get_stock_info: {error_detail}")
            return {
                "error": str(e),
                "symbol": symbol,
                "message": f"Lỗi: {str(e)}"
            }
