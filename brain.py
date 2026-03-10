import os
import asyncio
import logging
from datetime import datetime, timezone
from typing import Dict, Any, List, Optional, Tuple

# Import the Google Generative AI SDK
import google.generativeai as genai

# Assuming database.py provides specific data models and a DatabaseManager class
# The actual DatabaseManager and its associated data models (AISelfCheckResult, TradeLogEntry, AISystemFeedback)
# should be defined and implemented in database.py. For this file's standalone functionality and testing,
# we'll define minimal mock classes here, but the expectation is they come from database.py.
try:
    from database import DatabaseManager, AISelfCheckResult, TradeLogEntry, AISystemFeedback
except ImportError:
    # Mocks for standalone testing/development if database.py is not yet fully implemented
    logging.warning("database.py classes not found. Using mock DatabaseManager and data models.")

    class AISelfCheckResult:
        def __init__(self, can_proceed: bool, insight_summary: str):
            self.can_proceed = can_proceed
            self.insight_summary = insight_summary
        def __repr__(self) -> str:
            return f"AISelfCheckResult(can_proceed={self.can_proceed}, insight_summary='{self.insight_summary}')"

    class TradeLogEntry:
        def __init__(self, trade_id: str, symbol: str, status: str, analysis: str, timestamp: datetime = datetime.now(timezone.utc)):
            self.trade_id = trade_id
            self.symbol = symbol
            self.status = status
            self.analysis = analysis
            self.timestamp = timestamp
        def __repr__(self) -> str:
            return f"TradeLogEntry(trade_id='{self.trade_id}', symbol='{self.symbol}', status='{self.status}')"

    class AISystemFeedback:
        def __init__(self, timestamp: datetime, type: str, insight: str, full_details: Optional[str] = None):
            self.timestamp = timestamp
            self.type = type
            self.insight = insight
            self.full_details = full_details
        def __repr__(self) -> str:
            return f"AISystemFeedback(type='{self.type}', insight='{self.insight[:50]}...')"

    class DatabaseManager:
        """
        Mock DatabaseManager for demonstration purposes if database.py is not available.
        In a real scenario, this would interact with an SQLite database and have full CRUD.
        """
        def __init__(self, db_path: str = "alphapinger.db"):
            self.db_path = db_path
            self.ai_analyses: List[Dict[str, Any]] = []
            self.ai_feedback: List[AISystemFeedback] = []
            self.market_sentiment_data: Dict[str, Any] = {'score': 0.5, 'timestamp': datetime.now(timezone.utc)}
            self.fear_greed_data: Dict[str, Any] = {'value': 50, 'timestamp': datetime.now(timezone.utc)}
            self.news_summary_data: Dict[str, Any] = {'summary': "Market is stable.", 'timestamp': datetime.now(timezone.utc)}
            logging.info(f"Mock DatabaseManager initialized for {db_path}.")

        async def save_ai_analysis(self, trade_id: str, analysis: str, timestamp: datetime):
            logging.debug(f"Mock DB: Saving AI analysis for trade {trade_id}.")
            self.ai_analyses.append({"trade_id": trade_id, "analysis": analysis, "timestamp": timestamp})
            self.ai_feedback.append(AISystemFeedback(timestamp, "trade_analysis", f"Trade {trade_id} analyzed: {analysis[:100]}..."))

        async def get_ai_lessons_for_self_check(self, symbol: str, trade_type: str, limit: int = 5) -> List[TradeLogEntry]:
            logging.debug(f"Mock DB: Fetching AI lessons for {symbol} / {trade_type}.")
            # In a real DB, query for trades of this symbol/type, potentially filtering by success/failure
            # For mock, return some dummy data based on symbol
            relevant_lessons = [
                TradeLogEntry(f"MOCK_{i}", symbol, "WIN" if i % 2 == 0 else "LOSS", 
                              f"Mock analysis for {symbol} trade type {trade_type}. This trade was {'successful' if i % 2 == 0 else 'unsuccessful'} due to mock conditions.",
                              datetime.now(timezone.utc) - timedelta(days=i))
                for i in range(limit) if i < 2 # Provide at least two mock lessons
            ]
            return relevant_lessons

        async def save_ai_self_check_feedback(self, proposed_trade_id: str, symbol: str, trade_type: str, can_proceed: bool, ai_insight: str, full_gemini_response: str):
            logging.debug(f"Mock DB: Saving AI self-check feedback for {proposed_trade_id}.")
            self.ai_feedback.append(AISystemFeedback(
                timestamp=datetime.now(timezone.utc),
                type="self_check",
                insight=f"Proposed Trade {proposed_trade_id} ({symbol} {trade_type}): DECISION: {'Yes' if can_proceed else 'No'}. AI Insight: {ai_insight}",
                full_details=full_gemini_response
            ))

        async def get_latest_ai_feedback(self, limit: int = 5) -> List[AISystemFeedback]:
            logging.debug(f"Mock DB: Fetching latest AI feedback (limit={limit}).")
            return sorted(self.ai_feedback, key=lambda x: x.timestamp, reverse=True)[:limit]

        async def get_latest_market_sentiment(self) -> Optional[float]:
            return self.market_sentiment_data.get('score', 0.5)

        async def get_latest_fear_greed(self) -> Optional[int]:
            return self.fear_greed_data.get('value', 50)

        async def get_latest_news_summary(self) -> Optional[str]:
            return self.news_summary_data.get('summary', "Market is consolidating, no major news.")

        # Methods to update mock data (for testing or simulation in main.py/scanner.py)
        def update_market_sentiment(self, score: float):
            self.market_sentiment_data = {'score': score, 'timestamp': datetime.now(timezone.utc)}

        def update_fear_greed(self, value: int):
            self.fear_greed_data = {'value': value, 'timestamp': datetime.now(timezone.utc)}

        def update_news_summary(self, summary: str):
            self.news_summary_data = {'summary': summary, 'timestamp': datetime.now(timezone.utc)}


# --- Configuration ---
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
if not GEMINI_API_KEY or GEMINI_API_KEY == "YOUR_MOCK_GEMINI_API_KEY": # Check against default mock as well
    logging.error("GEMINI_API_KEY environment variable not set or is a mock key. Gemini functionality will be limited or fail.")
    # For robust production, raise an error here. For development, allow it to continue with a warning.

genai.configure(api_key=GEMINI_API_KEY)

# --- Logging Setup ---
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


class AlphaPingerBrain:
    """
    The core decision-making and AI learning component of AlphaPinger-V2-GodMode.
    It integrates market data with AI insights for strategic trading decisions.
    """
    def __init__(self, db_manager: DatabaseManager):
        self.db_manager = db_manager
        # Initialize Gemini model. Using gemini-pro for text-based analysis.
        self.gemini_model = genai.GenerativeModel('gemini-pro')
        logger.info("AlphaPingerBrain initialized with Gemini Pro model.")

    async def _get_current_market_context(self) -> Dict[str, Any]:
        """
        Helper to fetch relevant market context for Gemini analysis and self-check.
        This data is assumed to be aggregated and stored by scanner.py into the database.
        """
        return {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "market_sentiment_score": await self.db_manager.get_latest_market_sentiment(),
            "fear_greed_index": await self.db_manager.get_latest_fear_greed(),
            "news_summary": await self.db_manager.get_latest_news_summary(),
        }

    async def analyze_trade_with_gemini(self, trade_data: Dict[str, Any]) -> str:
        """
        Sends a closed trade's data to Gemini for in-depth analysis.
        The analysis focuses on success/failure factors relative to market context.

        Args:
            trade_data (Dict): A dictionary containing comprehensive trade details including:
                - trade_id (str): Unique identifier for the trade.
                - symbol (str): Trading pair (e.g., "ETHUSDT").
                - entry_price (float)
                - exit_price (float)
                - pnl_usd (float)
                - pnl_percent (float)
                - trade_type (str): "LONG" or "SHORT".
                - start_time (str): ISO formatted datetime of trade entry.
                - end_time (str): ISO formatted datetime of trade exit.
                - status (str): "WIN" or "LOSS".
                - reason_for_entry (str): A brief description of the strategy/conditions that led to entry.
                - initial_market_context (Dict): Market sentiment, F&G, news at trade entry.
                - final_market_context (Dict): Market sentiment, F&G, news at trade exit.

        Returns:
            str: The AI-generated analysis of the trade.
        """
        trade_id = trade_data.get('trade_id', 'UNKNOWN_TRADE')
        
        # Construct a detailed prompt for Gemini
        prompt = f"""
        You are an expert quantitative trading system's AI brain. Analyze the following trade data meticulously.
        Your task is to identify key factors that contributed to its success or failure, with a specific focus on
        the influence of news sentiment and the Fear & Greed index at both entry and exit.

        Trade Details:
        - Trade ID: {trade_id}
        - Symbol: {trade_data.get('symbol', 'N/A')}
        - Trade Type: {trade_data.get('trade_type', 'N/A')}
        - Entry Price: {trade_data.get('entry_price', 0.0):.2f} USD
        - Exit Price: {trade_data.get('exit_price', 0.0):.2f} USD
        - PnL (USD): {trade_data.get('pnl_usd', 0.0):.2f}
        - PnL (%): {trade_data.get('pnl_percent', 0.0):.2f}%
        - Status: {trade_data.get('status', 'N/A')}
        - Start Time: {trade_data.get('start_time', 'N/A')}
        - End Time: {trade_data.get('end_time', 'N/A')}
        - Reason for Entry: {trade_data.get('reason_for_entry', 'No specific reason provided.')}

        Market Context at Entry (Initial Conditions):
        - News Sentiment Score: {trade_data.get('initial_market_context', {}).get('market_sentiment_score', 'N/A')} (Range typically 0-1)
        - Fear & Greed Index: {trade_data.get('initial_market_context', {}).get('fear_greed_index', 'N/A')} (Range 0-100)
        - News Summary: {trade_data.get('initial_market_context', {}).get('news_summary', 'No specific news summary.')}

        Market Context at Exit (Final Conditions):
        - News Sentiment Score: {trade_data.get('final_market_context', {}).get('market_sentiment_score', 'N/A')}
        - Fear & Greed Index: {trade_data.get('final_market_context', {}).get('fear_greed_index', 'N/A')}
        - News Summary: {trade_data.get('final_market_context', {}).get('news_summary', 'No specific news summary.')}

        Provide a concise, professional analysis (max 300 words) focusing on:
        1.  What were the primary drivers of success or failure (e.g., strong trend, unexpected news, market reversal, entry timing)?
        2.  How did news sentiment and the Fear & Greed index evolve and impact the trade?
        3.  What is the single most important actionable insight or lesson learned from this trade to improve future decision-making for similar setups?
        """

        try:
            logger.info(f"Sending trade analysis request to Gemini for trade {trade_id}.")
            if GEMINI_API_KEY == "YOUR_MOCK_GEMINI_API_KEY":
                analysis_text = f"Mock Gemini analysis for {trade_id}: The trade was a {trade_data['status']} because of simulated factors. " \
                                "Real Gemini analysis would be available with a valid API key. Lesson: Verify API keys."
            else:
                response = await asyncio.to_thread(self.gemini_model.generate_content, prompt)
                analysis_text = response.text
            
            logger.info(f"Received Gemini analysis for trade {trade_id}.")

            # Save the analysis to the database for recursive knowledge
            await self.db_manager.save_ai_analysis(
                trade_id=trade_data.get('trade_id'),
                analysis=analysis_text,
                timestamp=datetime.now(timezone.utc)
            )
            return analysis_text
        except Exception as e:
            logger.error(f"Error analyzing trade {trade_id} with Gemini: {e}")
            return f"Error during AI analysis: {e}. Check API key and network connection."

    async def self_check_for_new_trade(self, proposed_trade_params: Dict[str, Any]) -> AISelfCheckResult:
        """
        Performs a 'Self-Check' by querying past AI analyses from the database.
        This prevents repeating known mistakes and leverages past successes.

        Args:
            proposed_trade_params (Dict): Contains details of the potential trade:
                - trade_id (str): A temporary unique ID for the proposed trade.
                - symbol (str): e.g., "ETHUSDT".
                - trade_type (str): e.g., "LONG", "SHORT".
                - entry_condition_summary (str): A brief summary of technical/market conditions triggering the trade.
                - current_market_context (Dict): Current market sentiment, F&G, news.

        Returns:
            AISelfCheckResult: Contains a boolean `can_proceed` and an `insight_summary`.
        """
        proposed_trade_id = proposed_trade_params.get('trade_id', 'PROPOSED_UNKNOWN')
        logger.info(f"Performing AI Self-Check for proposed trade {proposed_trade_id} on {proposed_trade_params.get('symbol')}.")

        # 1. Retrieve relevant past lessons from the database
        past_lessons = await self.db_manager.get_ai_lessons_for_self_check(
            symbol=proposed_trade_params.get('symbol', 'UNKNOWN'),
            trade_type=proposed_trade_params.get('trade_type', 'UNKNOWN'),
            limit=5 # Get a few recent relevant lessons
        )

        if not past_lessons:
            logger.info("No specific past lessons found for self-check. Proceeding with caution.")
            return AISelfCheckResult(can_proceed=True, insight_summary="No specific past lessons found. Proceed with standard strategy evaluation.")

        # 2. Formulate a prompt for Gemini to compare current conditions with past lessons
        lessons_summary = "\n".join([
            f"- Trade ID {lesson.trade_id} ({lesson.status}, {lesson.timestamp.isoformat()}): {lesson.analysis[:250]}..."
            for lesson in past_lessons
        ])

        prompt = f"""
        You are an intelligent trading system performing a critical self-check before executing a new trade.
        Your primary objective is to avoid repeating past mistakes and to capitalize on proven successful patterns.

        Proposed Trade Details:
        - Symbol: {proposed_trade_params.get('symbol')}
        - Trade Type: {proposed_trade_params.get('trade_type')}
        - Entry Conditions Summary: {proposed_trade_params.get('entry_condition_summary')}
        - Current Market Context (at time of proposal):
            - News Sentiment Score: {proposed_trade_params.get('current_market_context', {}).get('market_sentiment_score', 'N/A')}
            - Fear & Greed Index: {proposed_trade_params.get('current_market_context', {}).get('fear_greed_index', 'N/A')}
            - News Summary: {proposed_trade_params.get('current_market_context', {}).get('news_summary', 'No news summary.')}

        Relevant Past Lessons (from your recursive knowledge base):
        {lessons_summary}

        Based on the proposed trade details and these past lessons, provide a concise, actionable assessment:
        1.  Highlight any strong similarities to past *losing* trades that suggest this trade should be avoided or significantly modified.
        2.  Highlight any strong reinforcing patterns from past *winning* trades that suggest high probability.
        3.  Provide a clear 'Can Proceed' decision (Yes/No) and a concise 'Insight Summary' (max 200 words) justifying your decision.
            Format your response strictly as:
            DECISION: <Yes/No>
            SUMMARY: <Concise justification and actionable insight.>
        """

        try:
            logger.info("Sending self-check request to Gemini.")
            if GEMINI_API_KEY == "YOUR_MOCK_GEMINI_API_KEY":
                gemini_response_text = "DECISION: Yes\nSUMMARY: Mock self-check passed. Real insights require a valid Gemini API key. Conditions seem generally favorable based on provided data."
            else:
                response = await asyncio.to_thread(self.gemini_model.generate_content, prompt)
                gemini_response_text = response.text
            
            logger.info(f"Received Gemini self-check response.")

            # Parse Gemini's response
            can_proceed = True
            insight_summary = "AI Self-Check completed. Review AI's detailed insights."

            if "DECISION: No" in gemini_response_text:
                can_proceed = False
            
            summary_match = next((line for line in gemini_response_text.splitlines() if line.startswith("SUMMARY:")), None)
            if summary_match:
                insight_summary = summary_match.replace("SUMMARY:", "").strip()

            result = AISelfCheckResult(can_proceed=can_proceed, insight_summary=insight_summary)
            
            # Save the self-check result to the database for tracking decisions
            await self.db_manager.save_ai_self_check_feedback(
                proposed_trade_id=proposed_trade_id,
                symbol=proposed_trade_params.get('symbol', 'UNKNOWN'),
                trade_type=proposed_trade_params.get('trade_type', 'UNKNOWN'),
                can_proceed=can_proceed,
                ai_insight=insight_summary,
                full_gemini_response=gemini_response_text
            )
            return result

        except Exception as e:
            logger.error(f"Error during AI Self-Check: {e}")
            return AISelfCheckResult(can_proceed=True, insight_summary=f"AI Self-Check failed due to error: {e}. Proceeding without AI endorsement, exercise caution.")

    async def get_ai_learning_insights(self, limit: int = 5) -> List[AISystemFeedback]:
        """
        Retrieves the latest AI learning insights for display in the UI.
        These insights come from both trade analyses and self-check decisions.
        """
        logger.info(f"Fetching latest {limit} AI learning insights.")
        insights = await self.db_manager.get_latest_ai_feedback(limit=limit)
        return insights

    async def make_trading_decision(
        self,
        symbol: str,
        current_data: Dict[str, Any],  # e.g., from scanner.py: order book, whale data, trends, OF imbalances
        market_context: Dict[str, Any] # e.g., sentiment, F&G, news (pre-fetched from _get_current_market_context)
    ) -> Optional[Dict[str, Any]]:
        """
        The core function for making a trading decision.
        It integrates strategic filters from scanner.py with AI self-check and dynamic SL/TP.

        Args:
            symbol (str): The trading pair (e.g., "ETHUSDT").
            current_data (Dict): Pre-processed technical data from scanner.py. Expected keys:
                                 'trend_1h', 'trend_4h', 'order_flow_imbalance',
                                 'whale_activity', 'atr_value', 'current_price'.
            market_context (Dict): Aggregated market sentiment, F&G, news.

        Returns:
            Optional[Dict]: A dictionary with trade parameters if a trade is to be placed,
                            otherwise None. Example:
                            {'symbol': 'ETHUSDT', 'trade_type': 'LONG', 'amount': ...,
                             'entry_price': ..., 'stop_loss': ..., 'take_profit': ...,
                             'reason': '...', 'initial_market_context': {...} }
        """
        logger.info(f"Initiating trading decision for {symbol}...")

        # --- 1. Strategic Filters ---
        trend_1h = current_data.get('trend_1h')
        trend_4h = current_data.get('trend_4h')
        order_flow_imbalance = current_data.get('order_flow_imbalance') # e.g., "bullish", "bearish", None
        whale_activity = current_data.get('whale_activity') # e.g., "significant_buy_wall", "significant_sell_wall", None
        atr_value = current_data.get('atr_value')
        current_price = current_data.get('current_price')

        if not current_price:
            logger.warning(f"Current price not available for {symbol}. Cannot proceed with decision.")
            return None

        directional_bias = None
        trend_summary = "No dominant trend."

        # Trend Alignment: Botti treidaa vain päätrendin suuntaan (1h/4h aikajänne)
        if trend_1h == "up" and trend_4h == "up":
            directional_bias = "LONG"
            trend_summary = "Strong Bullish Trend (1h & 4h up)"
        elif trend_1h == "down" and trend_4h == "down":
            directional_bias = "SHORT"
            trend_summary = "Strong Bearish Trend (1h & 4h down)"
        else:
            logger.info(f"No strong trend alignment for {symbol}. Current trends: 1h={trend_1h}, 4h={trend_4h}. Skipping decision.")
            return None

        # Order Flow Imbalance (5min/1min entry trigger) - must align with trend
        if directional_bias == "LONG" and order_flow_imbalance != "bullish":
            logger.info(f"Long bias, but no bullish order flow imbalance detected for {symbol}. Skipping decision.")
            return None
        elif directional_bias == "SHORT" and order_flow_imbalance != "bearish":
            logger.info(f"Short bias, but no bearish order flow imbalance detected for {symbol}. Skipping decision.")
            return None
        elif not order_flow_imbalance:
             logger.info(f"No clear order flow imbalance detected for {symbol}. Skipping decision.")
             return None

        # Whale Tracking (confirmation/caution) - act as a soft filter or warning
        if (directional_bias == "LONG" and whale_activity == "significant_sell_wall") or \
           (directional_bias == "SHORT" and whale_activity == "significant_buy_wall"):
            logger.warning(f"{directional_bias} bias but detected conflicting whale activity ({whale_activity}) for {symbol}. This may increase risk.")
            # Decide if this is a hard stop or a flag for AI to consider. For now, it's a flag.

        # Prepare proposed trade parameters for AI Self-Check
        # A temporary trade_id for the proposed trade, for logging purposes
        proposed_trade_id = f"PROPOSED_{symbol}_{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}"
        proposed_trade_params = {
            "trade_id": proposed_trade_id,
            "symbol": symbol,
            "trade_type": directional_bias,
            "entry_condition_summary": (
                f"{trend_summary}, detected {order_flow_imbalance} order flow imbalance at {current_price:.2f}. "
                f"Whale activity: {whale_activity or 'none specified'}."
            ),
            "current_market_context": market_context
        }

        # --- 2. AI Deep Learning Loop - Self-Check ---
        self_check_result = await self.self_check_for_new_trade(proposed_trade_params)

        if not self_check_result.can_proceed:
            logger.warning(f"AI Self-Check advised against placing {directional_bias} trade on {symbol}: {self_check_result.insight_summary}")
            return None # Do not proceed with the trade

        logger.info(f"AI Self-Check green-lit trade on {symbol}: {self_check_result.insight_summary}")

        # --- 3. Calculate Volatility-Adjusted SL/TP (ATR-based) ---
        if not atr_value or atr_value <= 0:
            logger.warning(f"ATR value not available or invalid for {symbol}. Cannot set dynamic SL/TP. Skipping decision.")
            return None

        # Example ATR-based SL/TP (multipliers can be fine-tuned)
        sl_multiplier = 1.5 # 1.5 times ATR for Stop Loss
        tp_multiplier = 2.5 # 2.5 times ATR for Take Profit (Risk-Reward 1:1.67)

        stop_loss_price = 0.0
        take_profit_price = 0.0

        if directional_bias == "LONG":
            stop_loss_price = current_price - (atr_value * sl_multiplier)
            take_profit_price = current_price + (atr_value * tp_multiplier)
        elif directional_bias == "SHORT":
            stop_loss_price = current_price + (atr_value * sl_multiplier)
            take_profit_price = current_price - (atr_value * tp_multiplier)

        # Basic validation for SL/TP prices
        if (directional_bias == "LONG" and (stop_loss_price >= current_price or take_profit_price <= current_price)) or \
           (directional_bias == "SHORT" and (stop_loss_price <= current_price or take_profit_price >= current_price)):
            logger.warning(f"Calculated SL/TP for {directional_bias} is invalid for {symbol}. SL: {stop_loss_price:.2f}, Entry: {current_price:.2f}, TP: {take_profit_price:.2f}. Skipping.")
            return None

        # --- Construct the Final Trade Proposal ---
        # Assuming a fixed amount for simplicity, in a real system this would be calculated
        # based on virtual balance, risk percentage, and asset price.
        # For a 1x Spot trade, the amount would be the USDT value.
        trade_amount_usd = 100 # Example: Allocate 100 USDT for this trade
        
        trade_proposal = {
            "trade_id": proposed_trade_id,
            "symbol": symbol,
            "trade_type": directional_bias,
            "amount_usd": trade_amount_usd, # Amount in USDT for a 1x Spot trade
            "entry_price": current_price,
            "stop_loss": round(stop_loss_price, 2), # Round to 2 decimal places for price
            "take_profit": round(take_profit_price, 2),
            "reason": f"{trend_summary}, {order_flow_imbalance} order flow. Whale activity: {whale_activity or 'none'}. AI self-check: {self_check_result.insight_summary}",
            "initial_market_context": market_context, # Capture context at decision time
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
        logger.info(f"Final trade proposal for {symbol}: {trade_proposal}")
        return trade_proposal

# --- Main function for testing AlphaPingerBrain ---
async def main():
    """
    Demonstrates the functionality of AlphaPingerBrain with mock data.
    Requires GEMINI_API_KEY to be set in environment variables for actual Gemini calls.
    """
    from datetime import timedelta # Used for mock data timestamps

    # Ensure a mock API key is set if not already, for graceful testing
    if "GEMINI_API_KEY" not in os.environ:
        os.environ["GEMINI_API_KEY"] = "YOUR_MOCK_GEMINI_API_KEY"
        print("Warning: GEMINI_API_KEY not set, using mock key. Gemini will not be called.")
        print("Set a real GEMINI_API_KEY environment variable for actual AI analysis.")

    db_manager = DatabaseManager()
    brain = AlphaPingerBrain(db_manager)

    # Simulate market data updates from scanner.py into the database
    db_manager.update_market_sentiment(0.72)
    db_manager.update_fear_greed(68)
    db_manager.update_news_summary("Major positive developments in crypto regulation. Institutional adoption growing.")

    current_market_context = await brain._get_current_market_context()
    print(f"\n--- Current Market Context ---\n{current_market_context}\n")

    # --- Test 1: Simulate a losing trade for analysis ---
    loss_trade_data = {
        "trade_id": "TRADE_LOSS_ETH_001",
        "symbol": "ETHUSDT",
        "entry_price": 2000.0,
        "exit_price": 1950.0,
        "pnl_usd": -50.0,
        "pnl_percent": -2.5,
        "trade_type": "LONG",
        "start_time": (datetime.now(timezone.utc) - timedelta(hours=3)).isoformat(),
        "end_time": (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat(),
        "status": "LOSS",
        "reason_for_entry": "Strong bullish order flow 5min, 1h/4h uptrend confirmed. F&G 45.",
        "initial_market_context": {
            "market_sentiment_score": 0.55,
            "fear_greed_index": 45,
            "news_summary": "Market uncertainty, minor FUD about inflation."
        },
        "final_market_context": { # Context at exit, could be different
            "market_sentiment_score": 0.40,
            "fear_greed_index": 35,
            "news_summary": "Unexpected bearish macro news released during trade."
        }
    }
    print(f"--- Simulating Trade Loss for Analysis: {loss_trade_data['trade_id']} ---")
    analysis_loss = await brain.analyze_trade_with_gemini(loss_trade_data)
    print(f"Gemini Analysis for Loss:\n{analysis_loss}\n")

    # --- Test 2: Simulate a winning trade for analysis ---
    win_trade_data = {
        "trade_id": "TRADE_WIN_SOL_002",
        "symbol": "SOLUSDT",
        "entry_price": 100.0,
        "exit_price": 105.0,
        "pnl_usd": 50.0,
        "pnl_percent": 5.0,
        "trade_type": "LONG",
        "start_time": (datetime.now(timezone.utc) - timedelta(hours=2)).isoformat(),
        "end_time": (datetime.now(timezone.utc) - timedelta(minutes=30)).isoformat(),
        "status": "WIN",
        "reason_for_entry": "Bullish engulfing on 15min, positive news sentiment building up. F&G 55.",
        "initial_market_context": {
            "market_sentiment_score": 0.60,
            "fear_greed_index": 55,
            "news_summary": "Solana ecosystem growth, new project launches announced."
        },
        "final_market_context": current_market_context
    }
    print(f"--- Simulating Trade Win for Analysis: {win_trade_data['trade_id']} ---")
    analysis_win = await brain.analyze_trade_with_gemini(win_trade_data)
    print(f"Gemini Analysis for Win:\n{analysis_win}\n")

    # --- Test 3: Perform a Self-Check before a new trade (ETH, likely green-lit based on mock) ---
    proposed_eth_trade_params = {
        "trade_id": "PROPOSED_ETH_003",
        "symbol": "ETHUSDT",
        "trade_type": "LONG",
        "entry_condition_summary": "Strong bullish order flow, 1h/4h trend up, high social volume detected.",
        "current_market_context": current_market_context
    }
    print(f"--- Performing Self-Check for Proposed ETH Long (Expected Green) ---")
    eth_self_check = await brain.self_check_for_new_trade(proposed_eth_trade_params)
    print(f"Self-Check Result (ETH): Can Proceed={eth_self_check.can_proceed}, Insight='{eth_self_check.insight_summary}'\n")

    # --- Test 4: Make a full trading decision (ETHUSDT - should pass all filters) ---
    print(f"--- Attempting to make a full trading decision for ETHUSDT ---")
    eth_current_data = {
        'trend_1h': 'up',
        'trend_4h': 'up',
        'order_flow_imbalance': 'bullish',
        'whale_activity': None, # No significant whale activity
        'atr_value': 25.0, # Example ATR
        'current_price': 2100.0 # Example current price
    }
    trade_decision_eth = await brain.make_trading_decision("ETHUSDT", eth_current_data, current_market_context)
    if trade_decision_eth:
        print(f"Trading Decision for ETHUSDT:\n{trade_decision_eth}\n")
    else:
        print("No trade decision made for ETHUSDT.\n")

    # --- Test 5: Make a full trading decision (SOLUSDT - fails on Order Flow Imbalance) ---
    print(f"--- Attempting to make a full trading decision for SOLUSDT (No OF Imbalance) ---")
    sol_current_data_no_of = {
        'trend_1h': 'up',
        'trend_4h': 'up',
        'order_flow_imbalance': None, # No order flow imbalance - should cause rejection
        'whale_activity': None,
        'atr_value': 1.8,
        'current_price': 110.0
    }
    trade_decision_sol_no_of = await brain.make_trading_decision("SOLUSDT", sol_current_data_no_of, current_market_context)
    if trade_decision_sol_no_of:
        print(f"Trading Decision for SOLUSDT:\n{trade_decision_sol_no_of}\n")
    else:
        print("No trade decision made for SOLUSDT due to no OF imbalance (as expected).\n")

    # --- Test 6: Make a full trading decision (BTCUSDT - fails on Conflicting Trends) ---
    print(f"--- Attempting to make a full trading decision for BTCUSDT (Conflicting Trends) ---")
    btc_current_data_conflicting_trends = {
        'trend_1h': 'up',
        'trend_4h': 'down', # Conflicting trends - should cause rejection
        'order_flow_imbalance': 'bullish',
        'whale_activity': None,
        'atr_value': 500.0,
        'current_price': 30000.0
    }
    trade_decision_btc_conflicting = await brain.make_trading_decision("BTCUSDT", btc_current_data_conflicting_trends, current_market_context)
    if trade_decision_btc_conflicting:
        print(f"Trading Decision for BTCUSDT:\n{trade_decision_btc_conflicting}\n")
    else:
        print("No trade decision made for BTCUSDT due to conflicting trends (as expected).\n")

    # --- Test 7: Get latest AI learning insights for UI ---
    print(f"--- Latest AI Learning Insights for UI ---")
    latest_insights = await brain.get_ai_learning_insights(limit=10)
    for i, insight in enumerate(latest_insights):
        print(f"[{i+1}] [{insight.timestamp.strftime('%Y-%m-%d %H:%M')}] Type: {insight.type.upper()} -> {insight.insight}")
    print("\n")


if __name__ == "__main__":
    asyncio.run(main())