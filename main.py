# main.py

import asyncio
import os
import time
import logging
from decimal import Decimal, getcontext
from datetime import datetime, timezone

# Rich for a professional terminal UI
from rich.console import Console
from rich.layout import Layout
from rich.panel import Panel
from rich.live import Live
from rich.table import Table
from rich.text import Text
from rich import box
from rich.align import Align

# Import modules from the project's architecture
# These modules are assumed to be implemented in their respective files
# and expose the necessary functions as defined here.
try:
    import scanner
    import brain
    import database
except ImportError as e:
    # This block handles the case where other modules are not yet created
    # Providing mock implementations for development/testing of main.py
    # In a production environment, these imports should succeed.
    logging.error(f"Failed to import project modules: {e}. Using mock implementations.")
    
    class MockScanner:
        """Mock scanner for development without actual API calls."""
        def init_scanner(self, *args):
            logging.info("MockScanner initialized.")
        async def get_market_insights(self, target_symbols: list) -> dict:
            await asyncio.sleep(1) # Simulate API call delay
            current_time = datetime.now(timezone.utc)
            # Dummy data for demonstration
            eth_price = Decimal("2000.00") + Decimal(str(time.time() % 10 - 5)) # Fluctuate price
            sol_price = Decimal("100.00") + Decimal(str(time.time() % 5 - 2.5))
            
            # Simple trend logic
            eth_trend_1h = "UP" if (current_time.minute % 30) < 15 else "DOWN"
            eth_trend_4h = "STABLE"
            sol_trend_1h = "DOWN" if (current_time.minute % 20) < 10 else "UP"
            sol_trend_4h = "UP"
            
            # Trade signal logic - extremely simplistic for mock
            trade_signals = []
            if current_time.second % 60 < 5: # Trigger a signal every minute for 5 seconds
                if "ETH/USDT" in target_symbols:
                    if current_time.second % 10 < 5: # Buy signal
                         trade_signals.append({
                            'symbol': 'ETH/USDT', 'side': 'BUY', 'price': eth_price * Decimal("1.001"),
                            'quantity': Decimal("0.05"), 'sl': eth_price * Decimal("0.99"), 'tp': eth_price * Decimal("1.02")
                        })
                    else: # Sell signal
                         trade_signals.append({
                            'symbol': 'SOL/USDT', 'side': 'SELL', 'price': sol_price * Decimal("0.999"),
                            'quantity': Decimal("0.1"), 'sl': sol_price * Decimal("1.01"), 'tp': sol_price * Decimal("0.98")
                        })
            
            return {
                "overall_sentiment": float(50 + (time.time() % 50 - 25)), # Fluctuate sentiment
                "crypto_data": {
                    "ETH/USDT": {
                        "current_price": eth_price,
                        "trend_1h": eth_trend_1h,
                        "trend_4h": eth_trend_4h,
                        "volume_24h": Decimal("1500000000.00")
                    },
                    "SOL/USDT": {
                        "current_price": sol_price,
                        "trend_1h": sol_trend_1h,
                        "trend_4h": sol_trend_4h,
                        "volume_24h": Decimal("800000000.00")
                    }
                },
                "trade_signals": trade_signals
            }
    scanner = MockScanner()

    class MockBrain:
        """Mock brain for development."""
        def init_brain(self, *args):
            logging.info("MockBrain initialized.")
        async def analyze_trade(self, trade_details: dict):
            await asyncio.sleep(0.5)
            # In a real scenario, this would send to Gemini and store analysis
            logging.info(f"MockBrain: Analyzing trade {trade_details['symbol']} ({'Success' if trade_details['success'] else 'Failure'})")
            # This mock doesn't store anything, just simulates the call
        async def perform_self_check(self, symbol: str, side: str, current_market_context: dict) -> tuple[str, str]:
            await asyncio.sleep(0.2)
            # Very basic mock logic: sometimes recommend avoid
            if datetime.now().second % 7 == 0: # Avoid one out of seven times
                return "AVOID", "Market conditions are uncertain based on past learning (mock)."
            return "PROCEED", "No critical warnings from past learning (mock)."
    brain = MockBrain()

    class MockDatabase:
        """Mock database for development."""
        DB_PATH = ":memory:" # Use in-memory for mock
        async def init_db(self):
            logging.info("MockDatabase initialized (in-memory).")
            # A real DB would create tables here
        async def save_learning_insight(self, timestamp: datetime, summary: str, details: dict):
            await asyncio.sleep(0.1)
            logging.info(f"MockDatabase: Saving insight: {summary}")
            # This mock doesn't actually store, just simulates success
        async def get_all_learning_insights(self, limit: int = 10) -> list[dict]:
            await asyncio.sleep(0.1)
            # Return some mock insights if needed
            return []
    database = MockDatabase()


# Set decimal precision for all financial calculations to prevent floating-point errors
getcontext().prec = 10

# --- Configuration ---
# API keys are loaded from environment variables for security and flexibility.
# Provide placeholder values for initial setup, but ensure they are replaced in production.
BINANCE_API_KEY = os.getenv("BINANCE_API_KEY", "YOUR_BINANCE_API_KEY")
BINANCE_SECRET_KEY = os.getenv("BINANCE_SECRET_KEY", "YOUR_BINANCE_SECRET_KEY")
CRYPTOPANIC_API_KEY = os.getenv("CRYPTOPANIC_API_KEY", "1d8b5e3e1e4ea7c51e784082488ac85410bdfc54") # Provided in user request
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "YOUR_GEMINI_API_KEY")
FEAR_GREED_API_URL = os.getenv("FEAR_GREED_API_URL", "https://api.alternative.me/fng/?limit=1") # Public API, no key typically

# Trading Parameters
INITIAL_VIRTUAL_BALANCE = Decimal(os.getenv("INITIAL_VIRTUAL_BALANCE", "10000"))
TRADING_INTERVAL_SECONDS = int(os.getenv("TRADING_INTERVAL_SECONDS", "30")) # How often the main loop executes

# --- Logging Setup ---
# Configure logging to write to a file and display on the console.
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler("alphapinger_v2_godmode.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("AlphaPingerV2")

# --- Global State for Paper Trading and UI ---
virtual_balance: Decimal = INITIAL_VIRTUAL_BALANCE
# Stores details of open paper trades: {symbol: {'entry_price': Decimal, 'quantity': Decimal, 'side': 'BUY'/'SELL', 'sl': Decimal, 'tp': Decimal, 'entry_time': datetime}}
open_positions: dict = {}
market_sentiment_score: float = 0.0 # Aggregated sentiment score from data fusion
# Current status of key crypto assets for UI display
eth_sol_status: dict = {
    "ETH": {"price": Decimal("0.0"), "trend_1h": "N/A", "trend_4h": "N/A", "volume_24h": Decimal("0.0")},
    "SOL": {"price": Decimal("0.0"), "trend_1h": "N/A", "trend_4h": "N/A", "volume_24h": Decimal("0.0")},
}
# Stores recent AI learning insights for display in the UI
ai_learning_insights: list = []

# Rich Console instance
console = Console()

# --- Rich UI Components ---

def make_layout() -> Layout:
    """Defines the overall Rich UI layout for the dashboard."""
    layout = Layout(name="root")

    layout.split(
        Layout(name="header", size=3), # Top header for title and time
        Layout(name="main"), # Main content area
    )
    layout["main"].split_row(
        Layout(name="left_panel"),  # Left side for financial overview
        Layout(name="right_panel"), # Right side for AI insights and logs
    )
    layout["left_panel"].split(
        Layout(name="balance_sentiment", size=5), # Virtual balance and market sentiment
        Layout(name="eth_sol_status", ratio=2),   # ETH & SOL status table
        Layout(name="open_positions", ratio=3),   # Open positions table
    )
    layout["right_panel"].split(
        Layout(name="ai_insights", ratio=1), # AI learning insights
        Layout(name="log_feed", ratio=1)      # System log feed
    )
    return layout

def get_header_panel() -> Panel:
    """Generates the header panel for the dashboard."""
    return Panel(
        Align.center(
            Text("AlphaPinger-V2-GodMode: Ultra-Intelligent Autonomous Trading System", style="bold green reverse"),
            vertical="middle"
        ),
        subtitle=f"[dim]Current Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}[/]",
        border_style="dim white",
        box=box.DOUBLE_EDGE,
    )

def get_balance_sentiment_panel() -> Panel:
    """Generates the panel displaying virtual balance and market sentiment."""
    return Panel(
        f"[bold blue]Virtual Balance:[/][green] {virtual_balance:,.2f} USDT\n"
        f"[bold blue]Market Sentiment Score:[/][yellow] {market_sentiment_score:.2f}",
        title="[bold cyan]Overview[/]",
        border_style="blue",
        height=5 # Fixed height for consistent layout
    )

def get_eth_sol_status_table() -> Panel:
    """Generates a table displaying ETH & SOL current status."""
    table = Table(
        "Symbol", "Price", "Trend (1h)", "Trend (4h)", "Volume (24h)",
        title="[bold magenta]ETH & SOL Status[/]",
        header_style="bold italic white",
        style="dim",
        box=box.MINIMAL_DOUBLE_HEAD,
        min_width=50,
        show_lines=True
    )
    for symbol_key, data in eth_sol_status.items():
        price_val = data['price']
        price_style = "green" if price_val > eth_sol_status.get(symbol_key, {}).get("prev_price", price_val) else "red" if price_val < eth_sol_status.get(symbol_key, {}).get("prev_price", price_val) else "white"
        
        # Update prev_price for next cycle's comparison
        eth_sol_status[symbol_key]["prev_price"] = price_val

        table.add_row(
            symbol_key,
            Text(f"{price_val:,.2f}", style=price_style),
            Text(data['trend_1h'], style="green" if "UP" in data['trend_1h'] else "red" if "DOWN" in data['trend_1h'] else "white"),
            Text(data['trend_4h'], style="green" if "UP" in data['trend_4h'] else "red" if "DOWN" in data['trend_4h'] else "white"),
            f"{data['volume_24h']:,.2f}"
        )
    return Panel(table, border_style="magenta")

def get_open_positions_table() -> Panel:
    """Generates a table displaying all currently open paper trading positions."""
    table = Table(
        "Symbol", "Side", "Quantity", "Entry Price", "Current Price", "Unrealized PnL", "SL", "TP", "Age",
        title="[bold yellow]Open Positions[/]",
        header_style="bold italic white",
        style="dim",
        box=box.MINIMAL_DOUBLE_HEAD,
        min_width=50,
        show_lines=True
    )
    if not open_positions:
        table.add_row("[dim]No open positions[/]", "", "", "", "", "", "", "", "")
    else:
        for symbol_full, pos in open_positions.items():
            symbol_key = symbol_full.split('/')[0]
            current_price = eth_sol_status.get(symbol_key, {}).get("price", Decimal("0"))
            
            pnl = Decimal("0")
            pnl_style = "white"
            if current_price != Decimal("0"):
                if pos['side'] == 'BUY':
                    pnl = (current_price - pos['entry_price']) * pos['quantity']
                else: # SELL (short)
                    pnl = (pos['entry_price'] - current_price) * pos['quantity']
                pnl_style = "green" if pnl >= 0 else "red"
            
            age = datetime.now() - pos['entry_time']
            age_str = f"{int(age.total_seconds() // 3600)}h {int((age.total_seconds() % 3600) // 60)}m"

            table.add_row(
                symbol_full,
                Text(pos['side'], style="green" if pos['side'] == 'BUY' else "red"),
                f"{pos['quantity']:.4f}",
                f"{pos['entry_price']:.2f}",
                f"{current_price:.2f}",
                Text(f"{pnl:,.2f}", style=pnl_style),
                f"{pos['sl']:.2f}",
                f"{pos['tp']:.2f}",
                age_str
            )
    return Panel(table, border_style="yellow")

def get_ai_insights_panel() -> Panel:
    """Generates the panel displaying recent AI learning insights."""
    insights_text = Text()
    if not ai_learning_insights:
        insights_text.append("[dim]No recent AI insights yet.[/]")
    else:
        # Display last few insights, oldest first
        for insight in ai_learning_insights[-5:]: # Display up to last 5 insights
            insights_text.append(f"[bold white]- {insight['timestamp'].strftime('%H:%M:%S')} - [/]", style="dim")
            insights_text.append(f"[italic cyan]{insight['summary']}[/]\n")
    return Panel(
        insights_text,
        title="[bold green]AI Learning Insights[/]",
        border_style="green",
        height=15, # Fixed height
        padding=(0,1)
    )

class RichLogHandler(logging.Handler):
    """Custom logging handler to capture logs and display them in the Rich UI."""
    def __init__(self, max_lines=20):
        super().__init__()
        self.records = []
        self.max_lines = max_lines
        self.formatter = logging.Formatter("%(asctime)s - %(levelname)s - %(message)s")

    def emit(self, record):
        formatted_message = self.formatter.format(record)
        self.records.append(formatted_message)
        if len(self.records) > self.max_lines:
            self.records.pop(0) # Keep a rolling window of logs

log_handler = RichLogHandler()
logger.addHandler(log_handler) # Add custom handler to our logger instance

def get_log_feed_panel() -> Panel:
    """Generates the log feed panel from captured log records."""
    log_text = Text()
    for record_str in log_handler.records:
        # Basic parsing to colorize log levels for display
        if "ERROR" in record_str:
            log_text.append(record_str + "\n", style="bold red")
        elif "WARNING" in record_str:
            log_text.append(record_str + "\n", style="bold yellow")
        elif "INFO" in record_str:
            log_text.append(record_str + "\n", style="white")
        elif "DEBUG" in record_str:
            log_text.append(record_str + "\n", style="dim white")
        else:
            log_text.append(record_str + "\n")
    
    return Panel(
        log_text,
        title="[bold blue]System Log[/]",
        border_style="blue",
        height=15, # Fixed height
        padding=(0,1)
    )

def update_ui_layout(layout: Layout):
    """Updates the Rich layout with the latest data from the global state."""
    layout["header"].update(get_header_panel())
    layout["balance_sentiment"].update(get_balance_sentiment_panel())
    layout["eth_sol_status"].update(get_eth_sol_status_table())
    layout["open_positions"].update(get_open_positions_table())
    layout["ai_insights"].update(get_ai_insights_panel())
    layout["log_feed"].update(get_log_feed_panel())
    return layout

# --- Paper Trading Engine Functions ---

async def simulate_trade_entry(symbol: str, side: str, signal_price: Decimal, quantity: Decimal, sl: Decimal, tp: Decimal) -> bool:
    """
    Simulates entering a trade.
    For 1x Spot without leverage, 'BUY' means buying the asset.
    'SELL' as an opening position would mean short-selling. Given "1x Spot, ei vipua",
    we interpret this as either:
    1. Selling an asset already held (not opening a new position).
    2. For a trading system, it often implies a "virtual short" where the virtual balance acts as 1x collateral.
       We will use the latter for more dynamic strategy testing in paper trading.
    """
    global virtual_balance, open_positions

    # Ensure precision for calculations
    signal_price, quantity, sl, tp = map(Decimal, [signal_price, quantity, sl, tp])

    cost_or_collateral = signal_price * quantity
    
    if virtual_balance < cost_or_collateral:
        logger.warning(f"Insufficient virtual balance for {side} {quantity:.4f} {symbol} at {signal_price:.2f}. "
                       f"Required: {cost_or_collateral:,.2f} USDT, Available: {virtual_balance:,.2f} USDT.")
        return False

    # Deduct cost/collateral from virtual balance
    virtual_balance -= cost_or_collateral

    open_positions[symbol] = {
        'entry_price': signal_price,
        'quantity': quantity,
        'side': side,
        'sl': sl,
        'tp': tp,
        'entry_time': datetime.now() # Store entry time for age calculation
    }
    logger.info(f"OPENED {side} position for {quantity:.4f} {symbol} at {signal_price:,.2f}. SL: {sl:,.2f}, TP: {tp:,.2f}. "
                f"Virtual Balance: {virtual_balance:,.2f} USDT")
    return True

async def simulate_trade_exit(symbol: str, exit_price: Decimal, reason: str = "Manual/Signal"):
    """
    Simulates exiting an open trade, calculating PnL and updating virtual balance.
    Also triggers AI analysis for the closed trade.
    """
    global virtual_balance, open_positions, ai_learning_insights

    if symbol not in open_positions:
        logger.warning(f"Attempted to close position for {symbol}, but no open position found.")
        return

    pos = open_positions.pop(symbol)
    entry_price = pos['entry_price']
    quantity = pos['quantity']
    side = pos['side']
    exit_price = Decimal(exit_price) # Ensure exit price is Decimal

    pnl = Decimal("0")
    if side == 'BUY':
        pnl = (exit_price - entry_price) * quantity
        # Restore initial cost (collateral) + PnL
        virtual_balance += (entry_price * quantity) + pnl
    else: # SELL (short)
        pnl = (entry_price - exit_price) * quantity
        # Restore initial collateral + PnL
        virtual_balance += (entry_price * quantity) + pnl

    trade_details = {
        "symbol": symbol,
        "side": side,
        "entry_price": entry_price,
        "exit_price": exit_price,
        "quantity": quantity,
        "pnl": pnl,
        "reason": reason,
        "entry_time": pos['entry_time'],
        "exit_time": datetime.now(),
        "success": pnl >= 0,
        "virtual_balance_after": virtual_balance # Record balance after trade for context
    }
    
    logger.info(f"CLOSED {side} position for {quantity:.4f} {symbol} at {exit_price:,.2f}. "
                f"PnL: {pnl:,.2f} USDT ({'SUCCESS' if pnl >= 0 else 'FAILURE'}). Reason: {reason}. "
                f"New Virtual Balance: {virtual_balance:,.2f} USDT.")

    # Send this closed trade's details to the AI brain for analysis
    # The brain will then store its analysis in the database.
    try:
        await brain.analyze_trade(trade_details)
        ai_analysis_summary = f"Analyzed {symbol} {side} trade. PnL: {pnl:,.2f}. Outcome: {'Success' if pnl >= 0 else 'Failure'}."
        # Add to local insights for UI display
        ai_learning_insights.append({
            'timestamp': datetime.now(),
            'summary': ai_analysis_summary,
            'details': {} # Actual details from Gemini would populate this
        })
        # Keep insights list trim for UI
        if len(ai_learning_insights) > 10:
            ai_learning_insights.pop(0) # Remove oldest insight
    except Exception as e:
        logger.error(f"Error during AI analysis of trade {symbol}: {e}", exc_info=True)


async def check_open_positions_for_exit(current_market_data: dict):
    """
    Checks all open positions against current market prices to trigger Stop Loss (SL)
    or Take Profit (TP) conditions.
    """
    positions_to_close = []
    
    # Iterate over a copy of open_positions to allow modification during iteration
    for symbol_full, pos in list(open_positions.items()):
        symbol_key = symbol_full.split('/')[0] # e.g., ETH from ETH/USDT
        current_price = current_market_data.get(symbol_key, {}).get("current_price", Decimal("0"))
        
        if current_price == Decimal("0"):
            logger.warning(f"Cannot check {symbol_full} position, current price data not available in market_data.")
            continue

        trigger_sl = False
        trigger_tp = False

        if pos['side'] == 'BUY':
            if current_price <= pos['sl']:
                trigger_sl = True
            elif current_price >= pos['tp']:
                trigger_tp = True
        else: # SELL (short)
            if current_price >= pos['sl']: # SL for short is above entry price
                trigger_sl = True
            elif current_price <= pos['tp']: # TP for short is below entry price
                trigger_tp = True

        if trigger_sl:
            positions_to_close.append((symbol_full, current_price, "Stop Loss Hit"))
        elif trigger_tp:
            positions_to_close.append((symbol_full, current_price, "Take Profit Hit"))
        
        # Future enhancement: Add logic for reversal signals from scanner, if provided.
        # e.g., if scanner.get_market_insights() returns a specific 'close_position' signal.

    for symbol, exit_price, reason in positions_to_close:
        await simulate_trade_exit(symbol, exit_price, reason)


# --- Main Trading Loop ---

async def run_alpha_pinger():
    """
    The main asynchronous execution loop for the AlphaPinger-V2-GodMode trading system.
    This function orchestrates data collection, strategic filtering, AI decision making,
    paper trade execution, and UI updates.
    """
    global virtual_balance, market_sentiment_score, eth_sol_status, ai_learning_insights

    logger.info("Initializing AlphaPinger-V2-GodMode...")
    console.print(Panel("[bold green]AlphaPinger-V2-GodMode[/] [dim]Starting up...[/]", border_style="green"))

    # 1. Initialize Database
    try:
        await database.init_db()
        logger.info("Database initialized successfully.")
        # Load recent AI insights from DB for initial UI display
        loaded_insights = await database.get_all_learning_insights(limit=10)
        ai_learning_insights.extend([
            {'timestamp': insight['timestamp'], 'summary': insight['summary'], 'details': insight.get('details', {})}
            for insight in loaded_insights
        ])
    except Exception as e:
        logger.critical(f"Failed to initialize database: {e}", exc_info=True)
        console.print(Panel(f"[bold red]CRITICAL ERROR: Database initialization failed: {e}[/]", border_style="red"))
        return # Cannot proceed without a functional database

    # 2. Initialize Scanner and Brain modules with required API keys and DB path
    try:
        scanner.init_scanner(BINANCE_API_KEY, BINANCE_SECRET_KEY, CRYPTOPANIC_API_KEY, FEAR_GREED_API_URL)
        brain.init_brain(GEMINI_API_KEY, database.DB_PATH) # Brain needs DB path to store/retrieve insights
        logger.info("Scanner and Brain modules initialized.")
    except Exception as e:
        logger.critical(f"Failed to initialize scanner or brain: {e}", exc_info=True)
        console.print(Panel(f"[bold red]CRITICAL ERROR: Scanner/Brain initialization failed: {e}[/]", border_style="red"))
        return

    logger.info("System components initialized. Starting main trading loop.")
    
    # Define symbols the system will actively monitor and trade
    target_symbols = ["ETH/USDT", "SOL/USDT"]

    try:
        # Use Rich Live context manager for dynamic UI updates
        with Live(update_ui_layout(make_layout()), screen=True, refresh_per_second=4) as live:
            while True:
                # 3. Data Fusion and Strategic Filters (via Scanner)
                logger.info("Scanning market for insights and trade signals...")
                market_insights = {}
                try:
                    market_insights = await scanner.get_market_insights(target_symbols)
                    market_sentiment_score = market_insights.get("overall_sentiment", 0.0)

                    # Update ETH/SOL status for UI display
                    for symbol_key, data in eth_sol_status.items():
                        symbol_full = f"{symbol_key}/USDT"
                        if symbol_full in market_insights['crypto_data']:
                            crypto_data = market_insights['crypto_data'][symbol_full]
                            eth_sol_status[symbol_key]["price"] = Decimal(str(crypto_data.get("current_price", 0.0)))
                            eth_sol_status[symbol_key]["trend_1h"] = crypto_data.get("trend_1h", "N/A")
                            eth_sol_status[symbol_key]["trend_4h"] = crypto_data.get("trend_4h", "N/A")
                            eth_sol_status[symbol_key]["volume_24h"] = Decimal(str(crypto_data.get("volume_24h", 0.0)))
                    
                    trade_signals = market_insights.get("trade_signals", [])

                except Exception as e:
                    logger.error(f"Error during market scanning: {e}", exc_info=True)
                    trade_signals = [] # Clear signals on error to prevent bad trades

                # 4. Monitor and manage open positions (SL/TP)
                if open_positions:
                    # Pass relevant current market data for SL/TP checks
                    current_prices_for_exit_check = {
                        k.split('/')[0]: v for k, v in market_insights['crypto_data'].items()
                    }
                    await check_open_positions_for_exit(current_prices_for_exit_check)

                # 5. AI Deep Learning Loop - Self-Check & Trade Decision
                for signal in trade_signals:
                    symbol = signal['symbol']
                    side = signal['side']
                    signal_price = Decimal(str(signal['price']))
                    recommended_quantity = Decimal(str(signal['quantity']))
                    recommended_sl = Decimal(str(signal['sl']))
                    recommended_tp = Decimal(str(signal['tp']))

                    if symbol in open_positions:
                        # For simplicity, if a position is already open for this symbol,
                        # we currently ignore new signals to open another position.
                        # More advanced logic would include scaling in/out or reversing positions.
                        logger.info(f"Signal for {symbol} ({side}) received, but position already open. Ignoring new signal.")
                        continue # Skip to the next signal

                    # Recursive Knowledge: Perform AI Self-Check before making a new trade
                    logger.info(f"Performing AI self-check for potential {side} trade on {symbol}...")
                    ai_recommendation, ai_reason = await brain.perform_self_check(
                        symbol=symbol,
                        side=side,
                        current_market_context=market_insights # Provide full market context to AI
                    )

                    if ai_recommendation == "PROCEED":
                        logger.info(f"AI self-check passed for {symbol} {side} trade. Reason: {ai_reason}")
                        # 6. Paper Trading Engine - Execute Trade
                        success = await simulate_trade_entry(
                            symbol=symbol,
                            side=side,
                            signal_price=signal_price,
                            quantity=recommended_quantity,
                            sl=recommended_sl,
                            tp=recommended_tp
                        )
                        if not success:
                            logger.warning(f"Trade entry failed for {symbol} {side} despite AI recommendation.")
                    else:
                        logger.warning(f"AI self-check advised against {side} trade on {symbol}. Reason: {ai_reason}")
                        # Add this self-check decision to AI insights for UI
                        ai_learning_insights.append({
                            'timestamp': datetime.now(),
                            'summary': f"Self-check stopped {symbol} {side} trade: {ai_reason}",
                            'details': {'symbol': symbol, 'side': side, 'reason': ai_reason}
                        })
                        if len(ai_learning_insights) > 10: ai_learning_insights.pop(0)


                # Refresh the Rich UI with the latest state
                live.update(update_ui_layout(live.layout))
                await asyncio.sleep(TRADING_INTERVAL_SECONDS)

    except KeyboardInterrupt:
        logger.info("AlphaPinger-V2-GodMode stopped by user (KeyboardInterrupt).")
        console.print(Panel("[bold red]AlphaPinger-V2-GodMode[/] [dim]Shutting down gracefully...[/]", border_style="red"))
    except Exception as e:
        logger.critical(f"Unhandled critical error in main loop: {e}", exc_info=True)
        console.print(Panel(f"[bold red]CRITICAL ERROR: {e}[/]", border_style="red"))
    finally:
        logger.info("AlphaPinger-V2-GodMode shutdown complete.")
        # Any final cleanup actions can be performed here.


# --- Entry Point ---
if __name__ == "__main__":
    # Basic check for API key placeholders
    if "YOUR_" in BINANCE_API_KEY or "YOUR_" in BINANCE_SECRET_KEY or "YOUR_" in GEMINI_API_KEY:
        logger.warning("One or more API keys are placeholders. Please set them as environment variables or update main.py.")
        console.print(Panel("[bold yellow]WARNING:[/][dim] Some API keys are placeholders. Trading functionality might be limited.[/]", border_style="yellow"))

    # Run the main asynchronous trading loop
    asyncio.run(run_alpha_pinger())