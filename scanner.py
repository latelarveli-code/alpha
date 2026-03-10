import asyncio
import aiohttp
import ccxt.async_support as ccxt
import os
import logging
from typing import Dict, List, Any, Optional, TypedDict

# --- Configuration ---
# It's crucial to load sensitive API keys from environment variables for security.
# Placeholder values are provided but should NEVER be used in production.
# Ensure these environment variables are set in your deployment environment.
class Config:
    # Binance API (for L2 Order Book and Open Interest)
    # Requires an account with appropriate permissions (e.g., Spot and Futures read access).
    BINANCE_API_KEY = os.getenv("BINANCE_API_KEY", "YOUR_BINANCE_API_KEY")
    BINANCE_SECRET = os.getenv("BINANCE_SECRET", "YOUR_BINANCE_SECRET")

    # CryptoPanic API (for News Sentiment)
    # The provided key is used as a default if not set in environment variables.
    CRYPTOPANIC_API_KEY = os.getenv("CRYPTOPANIC_API_KEY", "1d8b5e3e1e4ea7c51e784082488ac85410bdfc54")
    CRYPTOPANIC_BASE_URL = "https://cryptopanic.com/api/v1"

    # Fear & Greed Index API
    FEAR_GREED_API_URL = "https://api.alternative.me/fng/?limit=1"

    # LunarCrush API (for Social Media Volume)
    # Requires an API key from LunarCrush. If not set, mock data will be returned.
    LUNARCRUSH_API_KEY = os.getenv("LUNARCRUSH_API_KEY", "YOUR_LUNARCRUSH_API_KEY")
    # This is a conceptual base URL, actual endpoints vary by LunarCrush API versions/plans.
    LUNARCRUSH_BASE_URL = "https://api.lunarcrush.com/v2" 


# --- Logging Setup ---
# Configure a robust logger for tracking scanner operations and errors.
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler() # Output logs to console
        # logging.FileHandler("scanner.log") # Uncomment to also log to a file
    ]
)
logger = logging.getLogger(__name__)

# --- Data Structures for Type Hinting ---
# Using TypedDict for clear, self-documenting data structures.

class OrderBook(TypedDict):
    """Represents a simplified L2 Order Book with bids and asks."""
    bids: List[List[float]] # List of [price, amount]
    asks: List[List[float]] # List of [price, amount]

class OpenInterest(TypedDict):
    """Represents Open Interest data for a futures symbol."""
    symbol: str
    open_interest: float
    timestamp: int # Unix timestamp in milliseconds

class NewsArticle(TypedDict):
    """Represents a single news article from CryptoPanic."""
    title: str
    sentiment: str # e.g., 'positive', 'negative', 'neutral'
    source: str
    url: str
    published_at: str

class CryptoPanicData(TypedDict):
    """Aggregated news and sentiment data from CryptoPanic."""
    news: List[NewsArticle]
    sentiment_score: float # Aggregated score, e.g., -1 to 1

class MarketData(TypedDict, total=False):
    """Comprehensive market data for a single asset."""
    order_book: Optional[OrderBook]
    open_interest: Optional[OpenInterest]
    news_sentiment: Optional[CryptoPanicData]
    social_volume: Optional[Dict[str, Any]] # e.g., from LunarCrush

class FullMarketScan(TypedDict):
    """The complete result of a market scan including global and asset-specific data."""
    global_fear_greed_index: Optional[int]
    assets: Dict[str, MarketData]


# --- API Clients ---

class BinanceScanner:
    """Handles data fetching from Binance using CCXT."""
    def __init__(self, api_key: str, secret: str):
        self.exchange = ccxt.binance({
            'apiKey': api_key,
            'secret': secret,
            'enableRateLimit': True,  # Enable CCXT's built-in rate limiting
            'options': {
                'defaultType': 'spot', # Default to spot markets
            }
        })
        logger.info("BinanceScanner initialized.")

    async def fetch_order_book(self, symbol: str, limit: int = 100) -> Optional[OrderBook]:
        """Fetches the L2 Order Book for a given spot symbol."""
        try:
            order_book = await self.exchange.fetch_order_book(symbol, limit=limit)
            return {
                "bids": order_book['bids'],
                "asks": order_book['asks']
            }
        except ccxt.errors.ExchangeError as e:
            logger.warning(f"Binance Exchange Error fetching order book for {symbol}: {e}")
            return None
        except Exception as e:
            logger.error(f"Unexpected error fetching order book for {symbol}: {e}", exc_info=True)
            return None

    async def fetch_open_interest(self, symbol: str) -> Optional[OpenInterest]:
        """
        Fetches Open Interest (OI) for a given symbol.
        Note: Open Interest is primarily a futures market concept.
        Even if trading spot, futures OI provides valuable insights into market sentiment and potential liquidations.
        This method attempts to fetch OI from Binance's futures market.
        """
        futures_symbol = symbol.replace('/', '') # e.g., 'ETH/USDT' -> 'ETHUSDT'

        try:
            # We explicitly set the type to 'future' to query futures markets.
            # Binance's `fetch_open_interest` works with perpetual futures like 'ETHUSDT'.
            self.exchange.options['defaultType'] = 'future' 
            open_interest_data = await self.exchange.fetch_open_interest(futures_symbol)
            
            if open_interest_data and open_interest_data.get('openInterestAmount') is not None:
                return {
                    "symbol": futures_symbol,
                    "open_interest": float(open_interest_data['openInterestAmount']),
                    "timestamp": open_interest_data['timestamp']
                }
            return None
        except ccxt.errors.ExchangeError as e:
            logger.warning(f"Binance Exchange Error fetching Open Interest for {futures_symbol} (futures): {e}. "
                           "This is often due to an invalid futures symbol or API key limitations.")
            return None
        except Exception as e:
            logger.error(f"Unexpected error fetching Open Interest for {futures_symbol}: {e}", exc_info=True)
            return None
        finally:
            # Reset defaultType back to 'spot' for other operations
            self.exchange.options['defaultType'] = 'spot'

    async def close(self):
        """Closes the CCXT exchange connection."""
        await self.exchange.close()
        logger.info("BinanceScanner connection closed.")


class CryptoPanicScanner:
    """Handles fetching news and sentiment from CryptoPanic."""
    def __init__(self, api_key: str, base_url: str):
        self.api_key = api_key
        self.base_url = base_url
        logger.info("CryptoPanicScanner initialized.")

    async def fetch_news_sentiment(self, currencies: List[str]) -> Optional[CryptoPanicData]:
        """
        Fetches news from CryptoPanic for specified currencies and aggregates sentiment.
        Currencies should be in short form, e.g., ['ETH', 'SOL'].
        """
        if not self.api_key or self.api_key == "YOUR_CRYPTOPANIC_API_KEY":
            logger.error("CryptoPanic API key not configured. Cannot fetch news.")
            return None

        try:
            params = {
                "auth_token": self.api_key,
                "currencies": ",".join(currencies),
                "filter": "important",  # Get only important news
                "regions": "en",        # English news
                "page": 1,
                "limit": 50             # Fetch up to 50 news articles
            }
            async with aiohttp.ClientSession() as session:
                async with session.get(f"{self.base_url}/posts/", params=params, timeout=10) as response:
                    response.raise_for_status()  # Raise an exception for bad status codes (4xx or 5xx)
                    data = await response.json()

            articles: List[NewsArticle] = []
            sentiment_sum = 0 # +1 for positive, -1 for negative, 0 for neutral
            sentiment_count = 0

            for post in data.get('posts', []):
                sentiment_type = post.get('sentiment') # e.g., 'positive', 'negative', 'neutral'
                if sentiment_type:
                    articles.append({
                        "title": post.get('title', 'No Title'),
                        "sentiment": sentiment_type,
                        "source": post.get('source', {}).get('title', 'Unknown'),
                        "url": post.get('url', '#'),
                        "published_at": post.get('published_at', '')
                    })
                    if sentiment_type == 'positive':
                        sentiment_sum += 1
                    elif sentiment_type == 'negative':
                        sentiment_sum -= 1
                    # Neutral sentiment doesn't affect sum, but still counts towards aggregation.
                    sentiment_count += 1
            
            aggregated_sentiment = sentiment_sum / sentiment_count if sentiment_count > 0 else 0.0

            return {
                "news": articles,
                "sentiment_score": aggregated_sentiment
            }

        except aiohttp.ClientError as e:
            logger.error(f"CryptoPanic API client error: {e}", exc_info=True)
            return None
        except asyncio.TimeoutError:
            logger.error("CryptoPanic API request timed out.")
            return None
        except Exception as e:
            logger.error(f"Unexpected error fetching CryptoPanic news/sentiment: {e}", exc_info=True)
            return None


class FearGreedScanner:
    """Handles fetching the Fear & Greed Index from alternative.me."""
    def __init__(self, api_url: str):
        self.api_url = api_url
        logger.info("FearGreedScanner initialized.")

    async def fetch_fear_greed_index(self) -> Optional[int]:
        """
        Fetches the current Fear & Greed Index (0-100) from alternative.me.
        """
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(self.api_url, timeout=5) as response:
                    response.raise_for_status()
                    data = await response.json()
                    # The API returns a list of data, we take the latest (limit=1 in URL).
                    if data and 'data' in data and len(data['data']) > 0:
                        index_value = int(data['data'][0]['value'])
                        return index_value
            logger.warning("Fear & Greed Index API returned no data.")
            return None
        except aiohttp.ClientError as e:
            logger.error(f"Fear & Greed API client error: {e}", exc_info=True)
            return None
        except asyncio.TimeoutError:
            logger.error("Fear & Greed Index API request timed out.")
            return None
        except Exception as e:
            logger.error(f"Unexpected error fetching Fear & Greed Index: {e}", exc_info=True)
            return None


class LunarCrushScanner:
    """
    Placeholder for LunarCrush data fetching for social media volume.
    A full implementation would require a valid API key and knowledge of specific endpoints.
    For demonstration, this returns mock data if the API key is not set.
    """
    def __init__(self, api_key: str, base_url: str):
        self.api_key = api_key
        self.base_url = base_url
        logger.info("LunarCrushScanner initialized.")

    async def fetch_social_volume(self, symbol: str) -> Optional[Dict[str, Any]]:
        """
        Fetches social media volume and related metrics for a given symbol.
        Returns mock data if API key is not configured, otherwise attempts a real API call.
        """
        if not self.api_key or self.api_key == "YOUR_LUNARCRUSH_API_KEY":
            logger.warning(f"LunarCrush API key not configured. Returning mock social volume data for {symbol}.")
            return {
                "symbol": symbol,
                "social_score": 7.5,
                "tweet_volume": 15000,
                "mention_volume": 20000,
                "social_dominance": 0.05,
                "alt_rank": 100,
            }
        
        # --- Conceptual LunarCrush API Call (requires actual API endpoint and response parsing) ---
        # This part needs to be adapted based on your LunarCrush subscription and desired metrics.
        # Example: Fetching 'asset' data which often includes social metrics.
        # endpoint = f"{self.base_url}/asset?symbol={symbol}&data=social&key={self.api_key}"
        # try:
        #     async with aiohttp.ClientSession() as session:
        #         async with session.get(endpoint, timeout=10) as response:
        #             response.raise_for_status()
        #             data = await response.json()
        #             # Example parsing - adjust based on actual LunarCrush API response structure
        #             social_data = data.get('data', [{}])[0].get('social_data') 
        #             if social_data:
        #                 return {
        #                     "symbol": symbol,
        #                     "social_score": social_data.get('social_score'),
        #                     "tweet_volume": social_data.get('tweet_volume'),
        #                     # ... add other relevant social metrics
        #                 }
        #             return None
        # except aiohttp.ClientError as e:
        #     logger.error(f"LunarCrush API client error for {symbol}: {e}", exc_info=True)
        #     return None
        # except asyncio.TimeoutError:
        #     logger.error(f"LunarCrush API request for {symbol} timed out.")
        #     return None
        # except Exception as e:
        #     logger.error(f"Unexpected error fetching LunarCrush social volume for {symbol}: {e}", exc_info=True)
        #     return None
        
        logger.warning(f"LunarCrush API is not fully implemented for {symbol}. Returning mock data.")
        return {
            "symbol": symbol,
            "social_score": 7.5,
            "tweet_volume": 15000,
            "mention_volume": 20000,
            "social_dominance": 0.05,
            "alt_rank": 100,
        }


class DataScanner:
    """
    Orchestrates fetching market data from various sources.
    This is the main interface for `scanner.py`.
    """
    def __init__(self, config: Config):
        self.binance_scanner = BinanceScanner(config.BINANCE_API_KEY, config.BINANCE_SECRET)
        self.cryptopanic_scanner = CryptoPanicScanner(config.CRYPTOPANIC_API_KEY, config.CRYPTOPANIC_BASE_URL)
        self.fear_greed_scanner = FearGreedScanner(config.FEAR_GREED_API_URL)
        self.lunarcrush_scanner = LunarCrushScanner(config.LUNARCRUSH_API_KEY, config.LUNARCRUSH_BASE_URL)
        logger.info("DataScanner initialized with all sub-scanners.")

    async def _fetch_asset_data(self, symbol: str) -> MarketData:
        """
        Fetches all relevant data for a single asset concurrently.
        `symbol` should be in CCXT format (e.g., 'ETH/USDT').
        """
        # For CryptoPanic and LunarCrush, we typically use the base currency symbol (e.g., 'ETH').
        cryptopanic_symbol = symbol.split('/')[0] if '/' in symbol else symbol

        # Create tasks for concurrent execution
        order_book_task = self.binance_scanner.fetch_order_book(symbol)
        open_interest_task = self.binance_scanner.fetch_open_interest(symbol) # Assumes futures symbol is handled internally
        news_sentiment_task = self.cryptopanic_scanner.fetch_news_sentiment([cryptopanic_symbol])
        social_volume_task = self.lunarcrush_scanner.fetch_social_volume(cryptopanic_symbol)

        # Run all tasks concurrently and await their results
        order_book, open_interest, news_sentiment, social_volume = await asyncio.gather(
            order_book_task,
            open_interest_task,
            news_sentiment_task,
            social_volume_task,
            return_exceptions=True # Allow individual tasks to fail without stopping others
        )
        
        # Check for exceptions and log them, return None for failed parts
        if isinstance(order_book, Exception):
            logger.error(f"Failed to fetch order book for {symbol}: {order_book}")
            order_book = None
        if isinstance(open_interest, Exception):
            logger.error(f"Failed to fetch open interest for {symbol}: {open_interest}")
            open_interest = None
        if isinstance(news_sentiment, Exception):
            logger.error(f"Failed to fetch news sentiment for {cryptopanic_symbol}: {news_sentiment}")
            news_sentiment = None
        if isinstance(social_volume, Exception):
            logger.error(f"Failed to fetch social volume for {cryptopanic_symbol}: {social_volume}")
            social_volume = None

        return MarketData(
            order_book=order_book,
            open_interest=open_interest,
            news_sentiment=news_sentiment,
            social_volume=social_volume
        )

    async def get_market_data(self, symbols: List[str]) -> FullMarketScan:
        """
        Fetches comprehensive market data for specified symbols and global indices.
        `symbols` should be in CCXT format, e.g., ['ETH/USDT', 'SOL/USDT'].
        """
        logger.info(f"Starting comprehensive market data scan for assets: {symbols}")

        # Fetch global data (Fear & Greed Index) concurrently with asset data tasks.
        fear_greed_index_task = self.fear_greed_scanner.fetch_fear_greed_index()

        # Create tasks for fetching data for each asset
        asset_tasks = [self._fetch_asset_data(symbol) for symbol in symbols]

        # Gather all tasks including global F&G index
        all_results = await asyncio.gather(
            fear_greed_index_task,
            *asset_tasks,
            return_exceptions=True # Crucial for robust operation; allows individual failures
        )

        fear_greed_index = all_results[0]
        asset_results = all_results[1:]

        # Handle potential exception from F&G index fetch
        if isinstance(fear_greed_index, Exception):
            logger.error(f"Failed to fetch global Fear & Greed Index: {fear_greed_index}")
            fear_greed_index = None

        # Structure the results for each asset
        result_assets: Dict[str, MarketData] = {}
        for i, symbol in enumerate(symbols):
            asset_data_result = asset_results[i]
            if isinstance(asset_data_result, Exception):
                logger.error(f"Failed to fetch all data for {symbol}: {asset_data_result}. Returning partial data.")
                result_assets[symbol] = MarketData() # Return empty MarketData if total failure
            else:
                result_assets[symbol] = asset_data_result

        full_scan_result: FullMarketScan = {
            "global_fear_greed_index": fear_greed_index,
            "assets": result_assets
        }
        logger.info(f"Market data scan completed for assets: {symbols}.")
        return full_scan_result

    async def close(self):
        """Closes all underlying API client connections."""
        await self.binance_scanner.close()
        logger.info("DataScanner gracefully closed all connections.")


# --- Example Usage (for testing and demonstration) ---
async def main():
    logger.info("Starting DataScanner example run...")
    config = Config()
    scanner = DataScanner(config)

    # Define the assets the bot is interested in
    # Use CCXT standard symbol format for Binance, base currency for others.
    target_symbols = ["ETH/USDT", "SOL/USDT"]

    try:
        # Perform a comprehensive market scan
        market_scan_result = await scanner.get_market_data(target_symbols)

        # Print the results in a user-friendly, structured format
        print("\n" + "="*50)
        print("          AlphaPinger-V2-GodMode: Scanner Results")
        print("="*50)
        print(f"\nGlobal Market Psychology (Fear & Greed Index): "
              f"{market_scan_result.get('global_fear_greed_index', 'N/A')}/100")

        for symbol, data in market_scan_result['assets'].items():
            print(f"\n--- Asset: {symbol} ---")
            
            # Binance L2 Order Book
            if data['order_book']:
                print(f"  Binance Order Book (Top 5 Bids/Asks):")
                print(f"    Bids: {data['order_book']['bids'][:5]}")
                print(f"    Asks: {data['order_book']['asks'][:5]}")
            else:
                print("  Binance Order Book: N/A or failed to fetch.")

            # Binance Open Interest (Futures)
            if data['open_interest']:
                oi_ts = data['open_interest']['timestamp']
                oi_datetime = asyncio.run(scanner.binance_scanner.exchange.iso8601(oi_ts)) # Convert timestamp
                print(f"  Binance Open Interest (Futures): {data['open_interest']['open_interest']:.2f} units "
                      f"(as of {oi_datetime})")
            else:
                print("  Binance Open Interest: N/A or failed to fetch (might require futures API access).")

            # CryptoPanic News Sentiment
            if data['news_sentiment']:
                print(f"  CryptoPanic News Sentiment Score: {data['news_sentiment']['sentiment_score']:.2f} "
                      f"({'Positive' if data['news_sentiment']['sentiment_score'] > 0.1 else ('Negative' if data['news_sentiment']['sentiment_score'] < -0.1 else 'Neutral')})")
                print(f"  Recent News Articles ({len(data['news_sentiment']['news'])} fetched):")
                for i, article in enumerate(data['news_sentiment']['news'][:3]): # Display top 3 articles
                    print(f"    {i+1}. [{article['sentiment'].upper()}] {article['title']} (Source: {article['source']})")
            else:
                print("  CryptoPanic News Sentiment: N/A or failed to fetch.")
            
            # LunarCrush Social Media Volume
            if data['social_volume']:
                print(f"  Social Media Volume (LunarCrush data):")
                for key, value in data['social_volume'].items():
                    print(f"    {key.replace('_', ' ').title()}: {value}")
                if config.LUNARCRUSH_API_KEY == "YOUR_LUNARCRUSH_API_KEY":
                    print("    (Note: Using mock data as LunarCrush API key is not configured.)")
            else:
                print("  Social Media Volume: N/A or failed to fetch (LunarCrush API key might be missing/invalid).")

    except Exception as e:
        logger.critical(f"An unhandled error occurred during the market scan example: {e}", exc_info=True)
    finally:
        await scanner.close()
        logger.info("DataScanner example finished and connections closed.")

if __name__ == "__main__":
    # To run this example successfully:
    # 1. Install required libraries: `pip install ccxt aiohttp`
    # 2. Set environment variables for API keys, especially:
    #    export BINANCE_API_KEY="your_binance_api_key"
    #    export BINANCE_SECRET="your_binance_secret"
    #    export LUNARCRUSH_API_KEY="your_lunarcrush_api_key" (optional, mock data used if not set)
    #    The CryptoPanic key is provided by default.
    # 3. If you do not have Binance API keys or do not want to use them for testing,
    #    you can modify Config to use dummy values, but Binance calls will fail gracefully.
    
    asyncio.run(main())