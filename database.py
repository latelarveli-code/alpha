import sqlite3
import logging
from contextlib import contextmanager
from datetime import datetime
from typing import List, Dict, Any, Generator, Optional

# --- Configuration ---
# The default path for the SQLite database file.
# In a larger project, this might be managed via a config file (e.g., config.py)
# or environment variables for easier deployment and configuration management.
DATABASE_FILE = "alphapinger_v2_godmode.db"

# --- Logging Setup ---
# Configure basic logging for the database operations.
# INFO level messages will show important events, while ERROR will highlight failures.
logging.basicConfig(level=logging.INFO,
                    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# --- Database Manager Class ---
class DatabaseManager:
    """
    Manages all interactions with the SQLite database for the AlphaPinger-V2-GodMode system.
    This class handles database connection management, table creation, and
    CRUD (Create, Read, Update, Delete) operations specifically for AI learning insights.
    """

    def __init__(self, db_path: str = DATABASE_FILE):
        """
        Initializes the DatabaseManager.
        Ensures the database file exists and creates necessary tables if they do not already exist.

        Args:
            db_path: The file path to the SQLite database. Defaults to DATABASE_FILE.
        """
        self.db_path = db_path
        self._initialize_database()

    @contextmanager
    def _get_connection(self) -> Generator[sqlite3.Connection, None, None]:
        """
        Provides a context-managed database connection.
        This ensures that the database connection is properly opened and
        automatically closed, even if errors occur during operations.

        Yields:
            A sqlite3.Connection object.

        Raises:
            sqlite3.Error: If a connection error occurs.
        """
        conn = None
        try:
            # Connect to the SQLite database.
            conn = sqlite3.connect(self.db_path)
            # Set row_factory to sqlite3.Row to allow accessing columns by name (like a dictionary).
            conn.row_factory = sqlite3.Row
            yield conn
        except sqlite3.Error as e:
            logger.error(f"Database connection error: {e}")
            raise  # Re-raise the exception after logging
        finally:
            if conn:
                conn.close() # Ensure the connection is always closed

    def _execute_query(self, query: str, params: tuple = ()) -> None:
        """
        Executes a given SQL query with optional parameters.
        This method is primarily used for DDL (Data Definition Language)
        like CREATE TABLE and DML (Data Manipulation Language) like INSERT, UPDATE, DELETE.

        Args:
            query: The SQL query string to execute.
            params: A tuple of parameters to bind to the query.

        Raises:
            sqlite3.Error: If the query execution fails.
        """
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute(query, params)
                conn.commit()  # Commit changes to the database
                logger.debug(f"Executed query: {query} with params: {params}")
        except sqlite3.Error as e:
            logger.error(f"Error executing query '{query}' with params {params}: {e}")
            raise

    def _fetch_query(self, query: str, params: tuple = ()) -> List[Dict[str, Any]]:
        """
        Executes a given SQL query and returns the results as a list of dictionaries.
        This method is used for SELECT (data retrieval) operations.

        Args:
            query: The SQL query string to execute.
            params: A tuple of parameters to bind to the query.

        Returns:
            A list of dictionaries, where each dictionary represents a row
            and column names are keys. Returns an empty list if no results.

        Raises:
            sqlite3.Error: If data fetching fails.
        """
        rows = []
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute(query, params)
                # Convert sqlite3.Row objects to standard dictionaries for easier handling
                rows = [dict(row) for row in cursor.fetchall()]
                logger.debug(f"Fetched {len(rows)} rows for query: {query} with params: {params}")
        except sqlite3.Error as e:
            logger.error(f"Error fetching data with query '{query}' with params {params}: {e}")
            raise
        return rows

    def _initialize_database(self) -> None:
        """
        Initializes the database by ensuring all required tables exist.
        This method is called during the DatabaseManager's instantiation.
        """
        logger.info(f"Initializing database at {self.db_path}")
        self.create_ai_learning_insights_table()
        # Add calls to create other tables here if the project expands
        logger.info("Database initialized successfully.")

    def create_ai_learning_insights_table(self) -> None:
        """
        Creates the 'ai_learning_insights' table if it does not already exist.
        This table stores the analysis results from the AI (Gemini Brain) for each trade,
        along with relevant market context (news, Fear & Greed).
        """
        query = """
        CREATE TABLE IF NOT EXISTS ai_learning_insights (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL,           -- UTC timestamp of the insight (ISO 8601 format)
            symbol TEXT NOT NULL,              -- Trading symbol (e.g., 'ETH/USDT')
            trade_type TEXT NOT NULL,          -- Type of trade ('LONG' or 'SHORT')
            entry_price REAL NOT NULL,         -- Price at which the trade was entered
            exit_price REAL NOT NULL,          -- Price at which the trade was exited
            pnl_percentage REAL NOT NULL,      -- Profit/Loss percentage of the trade
            outcome TEXT NOT NULL,             -- Outcome of the trade ('WIN', 'LOSS', 'BREAKEVEN')
            news_sentiment_score REAL,         -- News sentiment score at the time of trade (-1.0 to 1.0)
            fear_greed_index INTEGER,          -- Fear & Greed Index value (0 to 100)
            gemini_analysis TEXT NOT NULL,     -- Detailed analysis from Gemini Brain (text)
            recommended_actions TEXT           -- Actionable insights/recommendations for future trades
        );
        """
        self._execute_query(query)
        logger.info("Table 'ai_learning_insights' ensured to exist.")

    def save_ai_insight(self,
                        symbol: str,
                        trade_type: str,
                        entry_price: float,
                        exit_price: float,
                        pnl_percentage: float,
                        outcome: str,
                        gemini_analysis: str,
                        news_sentiment_score: Optional[float] = None,
                        fear_greed_index: Optional[int] = None,
                        recommended_actions: Optional[str] = None) -> None:
        """
        Saves a new AI learning insight into the 'ai_learning_insights' table.
        This method is called by the 'brain.py' module after Gemini has analyzed a closed trade.

        Args:
            symbol: The trading symbol (e.g., 'ETH/USDT').
            trade_type: The type of trade ('LONG' or 'SHORT').
            entry_price: The price at which the trade was entered.
            exit_price: The price at which the trade was exited.
            pnl_percentage: The Profit/Loss percentage of the trade.
            outcome: The outcome of the trade ('WIN', 'LOSS', 'BREAKEVEN').
            gemini_analysis: The detailed analysis text provided by the Gemini Brain.
            news_sentiment_score: Optional. The news sentiment score at the time of trade.
            fear_greed_index: Optional. The Fear & Greed Index value at the time of trade.
            recommended_actions: Optional. Actionable insights or suggestions derived from the analysis.
        """
        timestamp = datetime.utcnow().isoformat()  # Record timestamp in UTC ISO 8601 format
        query = """
        INSERT INTO ai_learning_insights (
            timestamp, symbol, trade_type, entry_price, exit_price,
            pnl_percentage, outcome, news_sentiment_score, fear_greed_index,
            gemini_analysis, recommended_actions
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
        """
        params = (
            timestamp, symbol, trade_type, entry_price, exit_price,
            pnl_percentage, outcome, news_sentiment_score, fear_greed_index,
            gemini_analysis, recommended_actions
        )
        self._execute_query(query, params)
        logger.info(f"AI insight for {symbol} ({outcome}, PnL: {pnl_percentage:.2f}%) saved successfully.")

    def get_latest_ai_insights(self, limit: int = 5) -> List[Dict[str, Any]]:
        """
        Retrieves the most recent AI learning insights from the database.
        Useful for displaying recent learning history in the UI or for quick checks.

        Args:
            limit: The maximum number of insights to retrieve. Defaults to 5.

        Returns:
            A list of dictionaries, where each dictionary represents an AI insight.
            Sorted by timestamp in descending order.
        """
        query = "SELECT * FROM ai_learning_insights ORDER BY timestamp DESC LIMIT ?;"
        return self._fetch_query(query, (limit,))

    def get_ai_insights_for_self_check(self,
                                        num_losses: int = 5,
                                        num_wins: int = 5) -> List[Dict[str, Any]]:
        """
        Retrieves a balanced set of recent loss and win insights specifically
        for the AI's 'Self-Check' mechanism. This allows the AI to learn from
        both successes and failures before making new trading decisions.

        Args:
            num_losses: The number of recent 'LOSS' insights to retrieve. Defaults to 5.
            num_wins: The number of recent 'WIN' insights to retrieve. Defaults to 5.

        Returns:
            A list of dictionaries, containing insights from recent wins and losses,
            sorted by timestamp in descending order.
        """
        insights: List[Dict[str, Any]] = []

        # Fetch recent 'LOSS' insights
        loss_query = "SELECT * FROM ai_learning_insights WHERE outcome = 'LOSS' ORDER BY timestamp DESC LIMIT ?;"
        insights.extend(self._fetch_query(loss_query, (num_losses,)))

        # Fetch recent 'WIN' insights
        win_query = "SELECT * FROM ai_learning_insights WHERE outcome = 'WIN' ORDER BY timestamp DESC LIMIT ?;"
        insights.extend(self._fetch_query(win_query, (num_wins,)))

        # Combine and sort insights by timestamp (most recent first).
        # Using a set of IDs to remove potential duplicates if logic were to overlap,
        # though with distinct outcome filters, it's less likely.
        # This approach ensures unique entries and then sorts them.
        unique_insights = {insight['id']: insight for insight in insights}
        return sorted(list(unique_insights.values()), key=lambda x: x['timestamp'], reverse=True)


    def get_ai_insights_by_symbol(self, symbol: str, limit: int = 10) -> List[Dict[str, Any]]:
        """
        Retrieves AI learning insights for a specific trading symbol.
        Useful for symbol-specific analysis or strategy adjustments.

        Args:
            symbol: The trading symbol to filter by (e.g., 'ETH/USDT').
            limit: The maximum number of insights to retrieve. Defaults to 10.

        Returns:
            A list of dictionaries, each representing an AI insight for the given symbol.
            Sorted by timestamp in descending order.
        """
        query = "SELECT * FROM ai_learning_insights WHERE symbol = ? ORDER BY timestamp DESC LIMIT ?;"
        return self._fetch_query(query, (symbol, limit))

    def get_all_ai_insights(self) -> List[Dict[str, Any]]:
        """
        Retrieves all AI learning insights stored in the database.
        Use with caution for very large databases as this can be memory-intensive.
        Mainly for full historical analysis or initial data loading.

        Returns:
            A list of dictionaries, each representing an AI insight.
            Sorted by timestamp in descending order.
        """
        query = "SELECT * FROM ai_learning_insights ORDER BY timestamp DESC;"
        return self._fetch_query(query)