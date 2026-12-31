"""
Stock Candlestick Chart — Single-file server.
Run with:  python server.py   (auto-creates .venv + installs deps)
Serves:     http://127.0.0.1:5000
"""

import subprocess
import sys
import os
import venv

# ---------------------------------------------------------------------------
# Virtual-environment bootstrap
# ---------------------------------------------------------------------------

HERE = os.path.dirname(os.path.abspath(__file__))
VENV_DIR = os.path.join(HERE, '.venv')
VENV_PY = os.path.join(VENV_DIR, 'Scripts' if os.name == 'nt' else 'bin', 'python')
REQUIRED = ['flask', 'flask-cors', 'yfinance', 'fear_and_greed']


def _in_our_venv():
    """Return True when running inside THIS script's .venv."""
    # If no .venv dir exists we can't be in it
    if not os.path.isdir(VENV_DIR):
        return False
    # Compare the current interpreter path with the venv's python path
    real = os.path.realpath(sys.executable)
    venv_real = os.path.realpath(VENV_PY)
    return real == venv_real


def _setup_venv():
    """Create .venv and install all required packages into it."""
    venv.create(VENV_DIR, with_pip=True)
    subprocess.check_call([VENV_PY, '-m', 'pip', 'install', '-q', *REQUIRED])


# If we are NOT already inside our venv, create it (if needed) and
# re-exec ourselves with the venv's Python interpreter.
if not _in_our_venv():
    if not os.path.isdir(VENV_DIR):
        print('Creating virtual environment …')
        _setup_venv()
    else:
        print('Reusing existing virtual environment …')
    print('Launching inside virtual environment …\n')
    sys.stdout.flush()
    os.execv(VENV_PY, [VENV_PY] + sys.argv)

# ---------------------------------------------------------------------------
# From here on we are running inside .venv — safe to import
# ---------------------------------------------------------------------------

from flask import Flask, jsonify, request
from flask_cors import CORS
import yfinance as yf
from fear_and_greed.cnn import get as get_fear_and_greed

# ---------------------------------------------------------------------------
# Embedded frontend (HTML + CSS + JS)
# ---------------------------------------------------------------------------

HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Stock Candlestick Chart</title>
    <style>
* { margin: 0; padding: 0; box-sizing: border-box; }
body { background-color: #1a1a2e; color: #e0e0e0; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Oxygen, Ubuntu, sans-serif; min-height: 100vh; }
.container { max-width: 1200px; margin: 0 auto; padding: 20px; }
h1 { text-align: center; margin-bottom: 30px; color: #4fc3f7; font-size: 2rem; }
.input-section { display: flex; justify-content: center; gap: 15px; margin-bottom: 30px; align-items: flex-start; }
.ticker-input-wrapper { position: relative; width: 300px; }
.ticker-search-dropdown { position: absolute; top: 100%; left: 0; right: 0; background-color: #2d2d44; border: 2px solid #4fc3f7; border-radius: 8px; margin-top: 4px; max-height: 240px; overflow-y: auto; z-index: 100; box-shadow: 0 8px 32px rgba(0, 0, 0, 0.3); }
.ticker-search-dropdown::-webkit-scrollbar { width: 8px; }
.ticker-search-dropdown::-webkit-scrollbar-track { background: #1a1a2e; border-radius: 4px; }
.ticker-search-dropdown::-webkit-scrollbar-thumb { background: #4a4a6a; border-radius: 4px; }
.ticker-search-dropdown::-webkit-scrollbar-thumb:hover { background: #4fc3f7; }
.ticker-search-item { padding: 10px 15px; cursor: pointer; border-bottom: 1px solid #363654; display: flex; align-items: center; transition: background-color 0.15s; }
.ticker-search-item:last-child { border-bottom: none; }
.ticker-search-item:hover { background-color: #3a3a54; }
.ticker-search-item .item-symbol { font-weight: bold; color: #4fc3f7; min-width: 70px; font-size: 0.95rem; }
.ticker-search-item .item-name { flex: 1; color: #b0b0c0; font-size: 0.9rem; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.ticker-search-item .item-exchange { color: #6a6a8a; font-size: 0.8rem; min-width: 100px; text-align: right; }
#tickerInput { padding: 12px 20px; border: 2px solid #4a4a6a; border-radius: 8px; background-color: #2d2d44; color: #e0e0e0; font-size: 1.1rem; width: 300px; outline: none; transition: border-color 0.3s; }
#tickerInput:focus { border-color: #4fc3f7; }
#loadBtn { padding: 12px 28px; background-color: #4fc3f7; color: #1a1a2e; border: none; border-radius: 8px; font-size: 1rem; font-weight: bold; cursor: pointer; transition: all 0.3s; }
#loadBtn:hover { background-color: #29b6f6; transform: translateY(-2px); box-shadow: 0 4px 15px rgba(79, 195, 247, 0.4); }
#loadBtn:active { transform: translateY(0); }
.toggle-btn { padding: 12px 20px; background-color: #2d2d44; color: #e0e0e0; border: 2px solid #4a4a6a; border-radius: 8px; font-size: 1rem; font-weight: bold; cursor: pointer; transition: all 0.3s; }
.toggle-btn:hover { background-color: #3a3a54; border-color: #4fc3f7; transform: translateY(-2px); box-shadow: 0 4px 15px rgba(79, 195, 247, 0.2); }
.toggle-btn:active { transform: translateY(0); }
.toggle-btn.active { background-color: #9c27b0; border-color: #ba68c8; color: #fff; }
.toggle-btn.active:hover { background-color: #ba68c8; box-shadow: 0 4px 15px rgba(156, 39, 176, 0.4); }
.error-message { color: #ff6b6b; text-align: center; margin-bottom: 20px; min-height: 24px; font-weight: 500; }
.chart-wrapper { width: 100%; height: 850px; background-color: #25253d; border-radius: 12px; box-shadow: 0 8px 32px rgba(0, 0, 0, 0.3); display: flex; flex-direction: column; overflow: hidden; }
.split-window { width: 100%; background-color: #25253d; }
.gutter { background-color: #1a1a2e; background-repeat: no-repeat; background-position: 50%; }
.gutter.gutter-vertical { cursor: row-resize; height: 6px; border-top: 1px solid #4a4a6a; border-bottom: 1px solid #4a4a6a; }
.gutter.gutter-vertical:hover { background-color: #4fc3f7; }
@media (max-width: 768px) { .container { padding: 15px; } h1 { font-size: 1.5rem; } #tickerInput { width: 200px; } }
.company-info-wrapper { margin-top: 30px; background-color: #25253d; border-radius: 12px; padding: 25px; box-shadow: 0 8px 32px rgba(0, 0, 0, 0.3); }
.company-info-wrapper h2 { color: #4fc3f7; margin-bottom: 20px; font-size: 1.5rem; border-bottom: 1px solid #4a4a6a; padding-bottom: 10px; }
.company-details { display: grid; grid-template-columns: repeat(auto-fill, minmax(250px, 1fr)); gap: 15px; margin-bottom: 25px; }
.info-item { background-color: #1a1a2e; padding: 12px 15px; border-radius: 8px; display: flex; justify-content: space-between; align-items: center; border: 1px solid #363654; }
.info-item strong { color: #9ea7b8; font-weight: 500; }
.info-item span, .info-item a { color: #e0e0e0; font-weight: 600; text-align: right; }
.info-item a { color: #4fc3f7; text-decoration: none; }
.info-item a:hover { text-decoration: underline; }
.company-summary { background-color: #1a1a2e; padding: 20px; border-radius: 8px; border: 1px solid #363654; }
.company-summary h3 { color: #4fc3f7; margin-bottom: 15px; font-size: 1.2rem; }
.company-summary p { color: #b0bac9; line-height: 1.6; font-size: 0.95rem; }
.fear-greed-section h3 { color: #4fc3f7; margin-bottom: 15px; font-size: 1.1rem; }
.fear-greed-bar-wrapper { display: flex; align-items: center; gap: 12px; margin-bottom: 8px; }
.fear-greed-bar { flex: 1; height: 24px; border-radius: 12px; background: linear-gradient(to right, #d32f2f 0%, #f44336 12.5%, #ff9800 25%, #fff176 37.5%, #f6f6f6 50%, #fff176 62.5%, #4caf50 75%, #2e7d32 87.5%, #1b5e20 100%); position: relative; overflow: visible; }
.fear-greed-value { font-size: 1.4rem; font-weight: bold; min-width: 48px; text-align: right; }
.fear-greed-label { font-size: 0.95rem; font-weight: 500; margin-bottom: 4px; }
.fear-greed-date { font-size: 0.8rem; color: #888; }
    </style>
</head>
<body>
    <div class="container">
        <h1>Stock Candlestick Chart</h1>
        <div class="input-section">
            <div class="ticker-input-wrapper">
                <input type="text" id="tickerInput" placeholder="Enter ticker symbol (e.g., SPY, GOOG)" maxlength="10">
                <div class="ticker-search-dropdown" id="tickerDropdown" style="display: none;"></div>
            </div>
            <button id="weeklyToggle" class="toggle-btn">Weekly</button>
            <button id="loadBtn">Load Chart</button>
        </div>
        <div id="errorMsg" class="error-message"></div>
        <div class="chart-wrapper" id="mainWrapper">
            <div id="chartPrice" class="split-window"></div>
            <div id="chartRSI" class="split-window"></div>
            <div id="chartStoch" class="split-window"></div>
            <div id="chartMACD" class="split-window"></div>
        </div>
        <div class="company-info-wrapper" id="companyInfoWrapper" style="display: none;">
            <h2 id="companyName">Company Information</h2>
            <div class="company-details" id="companyDetails"></div>
            <div class="company-summary"><h3>Business Summary</h3><p id="companySummary"></p></div>
            <div class="fear-greed-section" id="fearGreedSection" style="display: none;">
                <h3>CNN Fear & Greed Index</h3>
                <div class="fear-greed-bar-wrapper">
                    <div class="fear-greed-bar" id="fearGreedBar"></div>
                    <span class="fear-greed-value" id="fearGreedValue"></span>
                </div>
                <div class="fear-greed-label" id="fearGreedLabel"></div>
                <div class="fear-greed-date" id="fearGreedDate"></div>
            </div>
        </div>
    </div>
    <script src="https://cdn.plot.ly/plotly-latest.min.js"></script>
    <script src="https://cdnjs.cloudflare.com/ajax/libs/split.js/1.6.5/split.min.js"></script>
    <script>
document.addEventListener('DOMContentLoaded', function() {
    const tickerInput = document.getElementById('tickerInput');
    const loadBtn = document.getElementById('loadBtn');
    const errorMsg = document.getElementById('errorMsg');
    const chartPrice = document.getElementById('chartPrice');
    const chartRSI = document.getElementById('chartRSI');
    const chartStoch = document.getElementById('chartStoch');
    const chartMACD = document.getElementById('chartMACD');
    const companyInfoWrapper = document.getElementById('companyInfoWrapper');
    const companyName = document.getElementById('companyName');
    const companyDetails = document.getElementById('companyDetails');
    const companySummary = document.getElementById('companySummary');
    const fearGreedSection = document.getElementById('fearGreedSection');
    const fearGreedBar = document.getElementById('fearGreedBar');
    const fearGreedValue = document.getElementById('fearGreedValue');
    const fearGreedLabel = document.getElementById('fearGreedLabel');
    const fearGreedDate = document.getElementById('fearGreedDate');
    const tickerDropdown = document.getElementById('tickerDropdown');
    let splitInstance = null;
    let isWeekly = false;
    let weeklyData = null;
    let cachedDailyData = null;
    let originalSymbol = null;
    let cachedExtendedDailyData = null;
    let weeklyHistoryPeriod = '10y';
    let searchAbortController = null;
    let searchDebounceTimer = null;

    tickerInput.value = 'SPY';
    fetchAndRender('SPY', '5y');

    loadBtn.addEventListener('click', () => {
        const symbol = tickerInput.value.trim().toUpperCase();
        if (symbol) { cachedDailyData = null; originalSymbol = null; fetchAndRender(symbol, '5y'); }
    });

    tickerInput.addEventListener('keypress', (e) => {
        if (e.key === 'Enter') {
            const symbol = tickerInput.value.trim().toUpperCase();
            if (symbol) { cachedDailyData = null; originalSymbol = null; fetchAndRender(symbol, '5y'); }
        }
    });

    tickerInput.addEventListener('input', () => {
        const query = tickerInput.value.trim();
        if (query.length < 2) { tickerDropdown.style.display = 'none'; return; }
        if (searchAbortController) { searchAbortController.abort(); }
        clearTimeout(searchDebounceTimer);
        searchDebounceTimer = setTimeout(() => { searchTicker(query); }, 300);
    });

    tickerInput.addEventListener('keydown', (e) => {
        if (e.key === 'Escape') { tickerDropdown.style.display = 'none'; }
    });

    document.addEventListener('click', (e) => {
        if (!tickerInput.contains(e.target) && !tickerDropdown.contains(e.target)) { tickerDropdown.style.display = 'none'; }
    });

    const weeklyToggleBtn = document.getElementById('weeklyToggle');
    weeklyToggleBtn.addEventListener('click', () => {
        isWeekly = !isWeekly;
        weeklyToggleBtn.textContent = isWeekly ? 'Daily' : 'Weekly';
        weeklyToggleBtn.classList.toggle('active', isWeekly);
        if (isWeekly) {
            const symbol = tickerInput.value.trim().toUpperCase();
            fetchAndRender(symbol, weeklyHistoryPeriod);
        } else {
            const currentSymbol = tickerInput.value.trim().toUpperCase();
            const dailyData = cachedExtendedDailyData || cachedDailyData;
            if (currentSymbol === originalSymbol && dailyData) { renderChart(dailyData, currentSymbol); }
            else { fetchAndRender(currentSymbol, '5y'); }
        }
    });

    async function fetchAndRender(symbol, period) {
        errorMsg.textContent = '';
        try {
            const response = await fetch('/api/stock/' + symbol + '?t=' + Date.now() + '&period=' + period);
            const data = await response.json();
            if (!response.ok) throw new Error(data.error || 'Failed to fetch stock data');
            if (data.length === 0) throw new Error('No data found for this symbol');
            if (!splitInstance) {
                splitInstance = Split(['#chartPrice', '#chartRSI', '#chartStoch', '#chartMACD'], {
                    direction: 'vertical', sizes: [55, 15, 10, 20], minSize: 50, gutterSize: 6,
                    cursor: 'row-resize',
                    onDrag: () => { Plotly.Plots.resize(chartPrice); Plotly.Plots.resize(chartRSI); Plotly.Plots.resize(chartStoch); Plotly.Plots.resize(chartMACD); }
                });
            }
            if (!originalSymbol) { cachedDailyData = data; originalSymbol = symbol; }
            if (period !== '5y') { cachedExtendedDailyData = data; }
            weeklyData = aggregateToWeekly(data);
            renderChart(isWeekly ? weeklyData : data, symbol);
            loadCompanyInfo(symbol);
            loadFearAndGreed();
        } catch (error) {
            errorMsg.textContent = 'Error: ' + error.message;
            chartPrice.innerHTML = ''; chartRSI.innerHTML = ''; chartStoch.innerHTML = ''; chartMACD.innerHTML = '';
            companyInfoWrapper.style.display = 'none';
        }
    }

    async function loadCompanyInfo(symbol) {
        try {
            const response = await fetch('/api/stock_info/' + symbol + '?t=' + Date.now());
            if (!response.ok) { companyInfoWrapper.style.display = 'none'; return; }
            const info = await response.json();
            if (info.error) { companyInfoWrapper.style.display = 'none'; return; }
            companyName.textContent = '--- ' + (info.longName || symbol) + ' (' + symbol + ') ---';
            companyDetails.innerHTML = '';
            const infoMap = {
                "Sector": info.sector, "Industry": info.industry,
                "Website": info.website ? '<a href="' + info.website + '" target="_blank">' + info.website + '</a>' : null,
                "Currency": info.currency, "Market Cap": formatNumber(info.marketCap),
                "Shares Outstanding": formatNumber(info.sharesOutstanding),
                "P/E Ratio": formatValue(info.trailingPE), "Forward P/E": formatValue(info.forwardPE),
                "EPS (TTM)": formatValue(info.trailingEps), "Forward EPS": formatValue(info.forwardEps),
                "Beta": formatValue(info.beta), "Dividend Rate": formatValue(info.dividendRate),
                "Dividend Yield": formatValue(info.dividendYield), "Dividend payout ratio": formatValue(info.payoutRatio),
                "Ex-Dividend Date": formatDate(info.exDividendDate),
                "52 Week High": formatValue(info.fiftyTwoWeekHigh), "52 Week Low": formatValue(info.fiftyTwoWeekLow),
                "Avg. Volume": formatNumber(info.averageVolume),
                "Current Price": formatValue(info.currentPrice), "Regular Market Price": formatValue(info.regularMarketPrice),
                "Open": formatValue(info.open), "Previous Close": formatValue(info.previousClose),
                "Day High": formatValue(info.dayHigh), "Day Low": formatValue(info.dayLow),
                "Earnings Date": formatEarningsDate(info.earningsTimestampStart),
                "Recommendation": info.recommendationKey ? info.recommendationKey.charAt(0).toUpperCase() + info.recommendationKey.slice(1) : null
            };
            for (const [label, value] of Object.entries(infoMap)) {
                if (value !== null && value !== undefined && value !== 'N/A') {
                    const detailDiv = document.createElement('div');
                    detailDiv.className = 'info-item';
                    if (label === 'Website') { detailDiv.innerHTML = '<strong>' + label + ':</strong> ' + value; }
                    else { detailDiv.innerHTML = '<strong>' + label + ':</strong> <span>' + value + '</span>'; }
                    companyDetails.appendChild(detailDiv);
                }
            }
            if (info.longBusinessSummary) { companySummary.textContent = info.longBusinessSummary; document.querySelector('.company-summary').style.display = 'block'; }
            else { document.querySelector('.company-summary').style.display = 'none'; }
            companyInfoWrapper.style.display = 'block';
        } catch (error) { console.error("Failed to load company info:", error); companyInfoWrapper.style.display = 'none'; }
    }

    async function loadFearAndGreed() {
        try {
            const response = await fetch('/api/fear_and_greed?t=' + Date.now());
            if (!response.ok) { fearGreedSection.style.display = 'none'; return; }
            const fg = await response.json();
            if (fg.error) { fearGreedSection.style.display = 'none'; return; }
            const value = fg.value;
            const clampedValue = Math.max(0, Math.min(100, value));
            const percentage = (clampedValue / 100) * 100;
            fearGreedBar.style.setProperty('--bar-pos', percentage + '%');
            fearGreedBar.style.background = 'linear-gradient(to right, #d32f2f 0%, #f44336 12.5%, #ff9800 25%, #fff176 37.5%, #f6f6f6 50%, #fff176 62.5%, #4caf50 75%, #2e7d32 87.5%, #1b5e20 100%)';
            let indicator = fearGreedBar.querySelector('.fg-indicator');
            if (!indicator) { indicator = document.createElement('div'); indicator.className = 'fg-indicator'; fearGreedBar.appendChild(indicator); }
            indicator.style.cssText = 'position:absolute;top:50%;width:20px;height:20px;border-radius:50%;border:3px solid #fff;box-shadow:0 2px 8px rgba(0,0,0,0.4);background:#fff;transform:translate(-50%,-50%);left:' + percentage + '%;transition:left 0.5s ease;';
            let color, label;
            if (clampedValue < 20) { color = '#d32f2f'; label = 'Extreme Fear'; }
            else if (clampedValue < 40) { color = '#f44336'; label = 'Fear'; }
            else if (clampedValue < 60) { color = '#ff9800'; label = 'Neutral'; }
            else if (clampedValue < 80) { color = '#4caf50'; label = 'Greed'; }
            else { color = '#2e7d32'; label = 'Extreme Greed'; }
            fearGreedValue.textContent = Math.round(clampedValue);
            fearGreedValue.style.color = color;
            fearGreedLabel.textContent = label;
            fearGreedLabel.style.color = color;
            if (fg.last_update) { const d = new Date(fg.last_update); fearGreedDate.textContent = 'Last update: ' + d.toLocaleDateString('en-US', { year: 'numeric', month: 'short', day: 'numeric' }); }
            fearGreedSection.style.display = 'block';
        } catch (error) { console.error("Failed to load Fear & Greed index:", error); fearGreedSection.style.display = 'none'; }
    }

    async function searchTicker(query) {
        if (searchAbortController) { searchAbortController.abort(); }
        searchAbortController = new AbortController();
        try {
            const response = await fetch('/api/search?q=' + encodeURIComponent(query) + '&t=' + Date.now(), { signal: searchAbortController.signal });
            if (!response.ok) { tickerDropdown.style.display = 'none'; return; }
            const results = await response.json();
            renderTickerDropdown(results);
        } catch (error) { if (error.name !== 'AbortError') { console.error("Ticker search failed:", error); } }
    }

    function renderTickerDropdown(results) {
        if (!results || results.length === 0) { tickerDropdown.style.display = 'none'; return; }
        tickerDropdown.innerHTML = '';
        for (const item of results) {
            const div = document.createElement('div');
            div.className = 'ticker-search-item';
            const symbolSpan = document.createElement('span'); symbolSpan.className = 'item-symbol'; symbolSpan.textContent = item.symbol;
            const nameSpan = document.createElement('span'); nameSpan.className = 'item-name'; nameSpan.textContent = item.longname || item.shortname || '';
            const exchangeSpan = document.createElement('span'); exchangeSpan.className = 'item-exchange'; exchangeSpan.textContent = item.exchange + ' \u00b7 ' + item.type;
            div.appendChild(symbolSpan); div.appendChild(nameSpan); div.appendChild(exchangeSpan);
            div.addEventListener('click', () => { tickerInput.value = item.symbol; tickerDropdown.style.display = 'none'; cachedDailyData = null; originalSymbol = null; fetchAndRender(item.symbol, '5y'); });
            tickerDropdown.appendChild(div);
        }
        tickerDropdown.style.display = 'block';
    }

    function formatValue(val) { if (val === null || val === undefined) return 'N/A'; if (typeof val === 'number') return val.toFixed(2); return val; }
    function formatNumber(num) {
        if (num === null || num === undefined) return 'N/A';
        if (num >= 1000000000) return (num / 1000000000).toFixed(2) + 'B';
        if (num >= 1000000) return (num / 1000000).toFixed(2) + 'M';
        if (num >= 1000) return (num / 1000).toFixed(2) + 'K';
        return num.toLocaleString();
    }
    function formatDate(timestamp) { if (!timestamp) return 'N/A'; return new Date(timestamp * 1000).toISOString().split('T')[0]; }
    function formatEarningsDate(earningsStart) {
        if (earningsStart === null || earningsStart === undefined) return 'N/A';
        let tsValue = null;
        if (Array.isArray(earningsStart) && earningsStart.length > 0) { const nv = earningsStart.filter(v => typeof v === 'number'); if (nv.length > 0) tsValue = Math.min(...nv); }
        else if (typeof earningsStart === 'number') { tsValue = earningsStart; }
        return tsValue !== null ? formatDate(tsValue) : 'N/A';
    }

    function getWeekKey(dateStr) {
        const date = new Date(dateStr + 'T00:00:00');
        const year = date.getFullYear();
        const jan1 = new Date(year, 0, 1);
        const daysSinceJan1 = Math.floor((date - jan1) / (24 * 60 * 60 * 1000));
        const weekNum = Math.ceil((daysSinceJan1 + jan1.getDay() + 1) / 7);
        return year + '-W' + String(weekNum).padStart(2, '0');
    }

    function aggregateToWeekly(dailyData) {
        const weeks = new Map();
        for (const daily of dailyData) {
            const weekKey = getWeekKey(daily.date);
            if (!weeks.has(weekKey)) { weeks.set(weekKey, { date: weekKey, open: daily.open, close: daily.close, high: daily.high, low: daily.low }); }
            else { const existing = weeks.get(weekKey); existing.close = daily.close; existing.high = Math.max(existing.high, daily.high); existing.low = Math.min(existing.low, daily.low); }
        }
        return Array.from(weeks.values()).sort((a, b) => a.date.localeCompare(b.date));
    }

    function calculateSMA(values, period) {
        const sma = [];
        for (let i = 0; i < values.length; i++) {
            if (i < period - 1) { sma.push(null); }
            else { let sum = 0; for (let j = 0; j < period; j++) { sum += values[i - j]; } sma.push(sum / period); }
        }
        return sma;
    }

    function calculateStandardDeviation(values, period) {
        const stdDev = [];
        for (let i = 0; i < values.length; i++) {
            if (i < period - 1) { stdDev.push(null); }
            else {
                let sum = 0; for (let j = 0; j < period; j++) { sum += values[i - j]; }
                const mean = sum / period; let sqDiffSum = 0;
                for (let j = 0; j < period; j++) { sqDiffSum += Math.pow(values[i - j] - mean, 2); }
                stdDev.push(Math.sqrt(sqDiffSum / period));
            }
        }
        return stdDev;
    }

    function calculateEMA(values, period) {
        const ema = []; const multiplier = 2 / (period + 1);
        let firstIdx = 0;
        while(firstIdx < values.length && values[firstIdx] === null) { ema.push(null); firstIdx++; }
        if (firstIdx >= values.length) return ema;
        let sum = 0, count = 0;
        for (let i = firstIdx; i < Math.min(firstIdx + period, values.length); i++) {
            sum += values[i]; count++;
            if (count < period) { ema.push(null); }
            else { ema.push(sum / period); }
        }
        for (let i = firstIdx + period; i < values.length; i++) {
            const currentVal = values[i], prevEma = ema[i - 1];
            ema.push((currentVal - prevEma) * multiplier + prevEma);
        }
        return ema;
    }

    function calculateMACD(closes) {
        const ema12 = calculateEMA(closes, 12), ema26 = calculateEMA(closes, 26);
        const macdLine = [];
        for (let i = 0; i < closes.length; i++) {
            if (ema12[i] !== null && ema26[i] !== null) { macdLine.push(ema12[i] - ema26[i]); } else { macdLine.push(null); }
        }
        const signalLine = calculateEMA(macdLine, 9);
        const histogram = [];
        for (let i = 0; i < closes.length; i++) {
            if (macdLine[i] !== null && signalLine[i] !== null) { histogram.push(macdLine[i] - signalLine[i]); } else { histogram.push(null); }
        }
        return { macdLine, signalLine, histogram };
    }

    function calculateRSI(closes, period) {
        if (period === undefined) period = 14;
        const rsi = []; let gains = 0, losses = 0;
        for (let i = 0; i < closes.length; i++) {
            if (i < period) {
                rsi.push(null);
                if (i > 0) { const diff = closes[i] - closes[i - 1]; if (diff > 0) gains += diff; else losses -= diff; }
                if (i === period - 1) { gains /= period; losses /= period; }
            } else {
                const diff = closes[i] - closes[i - 1]; let currentGain = 0, currentLoss = 0;
                if (diff > 0) currentGain = diff; else currentLoss = -diff;
                gains = (gains * (period - 1) + currentGain) / period;
                losses = (losses * (period - 1) + currentLoss) / period;
                rsi.push(losses === 0 ? 100 : 100 - (100 / (1 + gains / losses)));
            }
        }
        return rsi;
    }

    function calculateStochastic(highs, lows, closes, period, smoothK, smoothD) {
        if (period === undefined) period = 14;
        if (smoothK === undefined) smoothK = 3;
        if (smoothD === undefined) smoothD = 3;
        const fastK = [];
        for (let i = 0; i < closes.length; i++) {
            if (i < period - 1) { fastK.push(null); }
            else {
                let highestHigh = highs[i], lowestLow = lows[i];
                for (let j = 0; j < period; j++) { if (highs[i - j] > highestHigh) highestHigh = highs[i - j]; if (lows[i - j] < lowestLow) lowestLow = lows[i - j]; }
                fastK.push(highestHigh === lowestLow ? 50 : ((closes[i] - lowestLow) / (highestHigh - lowestLow)) * 100);
            }
        }
        const slowK = calculateSMA(fastK, smoothK);
        const slowD = calculateSMA(slowK, smoothD);
        return { k: slowK, d: slowD };
    }

    function renderChart(data, symbol) {
        const dates = data.map(function(d) { return d.date.substring(2); });
        const closes = data.map(function(d) { return d.close; });
        const highs = data.map(function(d) { return d.high; });
        const lows = data.map(function(d) { return d.low; });
        var targetVisiblePoints = 504;
        var startIdx = data.length >= targetVisiblePoints ? data.length - targetVisiblePoints : 0;
        var visibleClosesForYAxis = closes.slice(startIdx);
        var yMin = Math.min.apply(null, visibleClosesForYAxis) * 0.95;
        var yMax = Math.max.apply(null, visibleClosesForYAxis) * 1.05;
        var visibleData = data, visibleDates = dates, visibleCloses = closes;
        var sma10 = calculateSMA(closes, 10), sma50 = calculateSMA(closes, 50);
        var sma20 = calculateSMA(closes, 20), sma200 = calculateSMA(closes, 200);
        var bbPeriod = 20;
        var stdDev20 = calculateStandardDeviation(closes, bbPeriod);
        var upperBBVisible = sma20.map(function(s, i) { return s === null ? null : s + 2 * stdDev20[i]; });
        var lowerBBVisible = sma20.map(function(s, i) { return s === null ? null : s - 2 * stdDev20[i]; });
        var increasingColor = '#26a69a', decreasingColor = '#ef5350';
        var macdData = calculateMACD(closes), rsiData = calculateRSI(closes), stochData = calculateStochastic(highs, lows, closes);
        var macdLineTrace = { type: 'scatter', x: visibleDates, y: macdData.macdLine, mode: 'line', line: { color: '#2962FF' }, name: 'MACD', yaxis: 'y4' };
        var macdSignalTrace = { type: 'scatter', x: visibleDates, y: macdData.signalLine, mode: 'line', line: { color: '#FF6D00' }, name: 'Signal', yaxis: 'y4' };
        var macdHistogramTrace = { type: 'bar', x: visibleDates, y: macdData.histogram, marker: { color: macdData.histogram.map(function(h) { return h >= 0 ? increasingColor : decreasingColor; }) }, name: 'Histogram', yaxis: 'y4' };
        var rsiTrace = { type: 'scatter', x: visibleDates, y: rsiData, mode: 'line', line: { color: '#AA00FF' }, name: 'RSI', yaxis: 'y2' };
        var rsiOverbought = { type: 'scatter', x: visibleDates, y: Array(visibleDates.length).fill(70), mode: 'line', line: { color: '#757575', dash: 'dash' }, name: 'RSI 70', yaxis: 'y2', hoverinfo: 'none' };
        var rsiOversold = { type: 'scatter', x: visibleDates, y: Array(visibleDates.length).fill(30), mode: 'line', line: { color: '#757575', dash: 'dash' }, name: 'RSI 30', yaxis: 'y2', hoverinfo: 'none' };
        var stochKTrace = { type: 'scatter', x: visibleDates, y: stochData.k, mode: 'line', line: { color: '#2962FF' }, name: '%K', yaxis: 'y3' };
        var stochDTrace = { type: 'scatter', x: visibleDates, y: stochData.d, mode: 'line', line: { color: '#FF6D00' }, name: '%D', yaxis: 'y3' };
        var stochOverbought = { type: 'scatter', x: visibleDates, y: Array(visibleDates.length).fill(80), mode: 'line', line: { color: '#757575', dash: 'dash' }, name: 'Stoch 80', yaxis: 'y3', hoverinfo: 'none' };
        var stochOversold = { type: 'scatter', x: visibleDates, y: Array(visibleDates.length).fill(20), mode: 'line', line: { color: '#757575', dash: 'dash' }, name: 'Stoch 20', yaxis: 'y3', hoverinfo: 'none' };
        var candleTrace = { type: 'candlestick', x: visibleDates, open: visibleData.map(function(d) { return d.open; }), close: visibleCloses, high: visibleData.map(function(d) { return d.high; }), low: visibleData.map(function(d) { return d.low; }), increasing: { line: { color: increasingColor } }, decreasing: { line: { color: decreasingColor } }, hoverlabel: { bgcolor: '#1a1a2e', bordercolor: '#4fc3f7', font: { color: '#e0e0e0' } }, name: 'Candlesticks' };
        var sma200Trace = { type: 'scatter', x: visibleDates, y: sma200, mode: 'line', line: { color: '#e91e63', width: 2 }, name: 'SMA 200', hoverlabel: { bgcolor: '#1a1a2e', bordercolor: '#e91e63', font: { color: '#e0e0e0' } } };
        var upperTrace = { type: 'scatter', x: visibleDates, y: upperBBVisible, mode: 'line', line: { color: '#ff9800', width: 1, dash: 'dot' }, name: 'Upper BB (2\u03c3)', hoverlabel: { bgcolor: '#1a1a2e', bordercolor: '#ff9800', font: { color: '#e0e0e0' } } };
        var sma50Trace = { type: 'scatter', x: visibleDates, y: sma50, mode: 'line', line: { color: '#4caf50', width: 1 }, name: 'SMA 50', hoverlabel: { bgcolor: '#1a1a2e', bordercolor: '#4caf50', font: { color: '#e0e0e0' } } };
        var sma20Trace = { type: 'scatter', x: visibleDates, y: sma20, mode: 'line', line: { color: '#2196f3', width: 1 }, name: 'SMA 20', hoverlabel: { bgcolor: '#1a1a2e', bordercolor: '#2196f3', font: { color: '#e0e0e0' } } };
        var lowerTrace = { type: 'scatter', x: visibleDates, y: lowerBBVisible, mode: 'line', line: { color: '#ff9800', width: 1, dash: 'dot' }, name: 'Lower BB (2\u03c3)', hoverlabel: { bgcolor: '#1a1a2e', bordercolor: '#ff9800', font: { color: '#e0e0e0' } } };
        var baseLayout = { plot_bgcolor: '#25253d', paper_bgcolor: '#25253d', margin: { l: 60, r: 30, t: 10, b: 20 }, showlegend: false, dragmode: 'zoom', xaxis: { rangeslider: { visible: false }, gridcolor: '#4a4a6a', tickfont: { color: '#b0b0c0' }, type: 'category', range: [startIdx, data.length - 1] } };
        if (isWeekly) {
            var monthNames = ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
            var monthlyTickDates = []; var lastLabel = '';
            for (var i = 0; i < visibleDates.length; i++) {
                var weekKey = visibleData[i].date;
                var parts = weekKey.split('-W');
                var weekNum = parseInt(parts[1]), year = parseInt(parts[0]);
                var monthIdx = Math.min(11, Math.floor((weekNum - 1) / 4.345));
                var label = monthNames[monthIdx] + ' ' + String(year).slice(2);
                if (label !== lastLabel) { monthlyTickDates.push({ step: i, label: label }); lastLabel = label; }
            }
            if (monthlyTickDates.length > 0) { baseLayout.xaxis.tickvals = monthlyTickDates.map(function(t) { return t.step; }); baseLayout.xaxis.ticktext = monthlyTickDates.map(function(t) { return t.label; }); }
        }
        var config = { responsive: true, displayModeBar: false };
        var layoutPrice = JSON.parse(JSON.stringify(baseLayout));
        layoutPrice.title = { text: symbol + ' Price', font: { size: 14, color: '#e0e0e0' } };
        layoutPrice.margin.t = 40; layoutPrice.margin.b = 40; layoutPrice.xaxis.showticklabels = false;
        layoutPrice.yaxis = { gridcolor: '#4a4a6a', tickfont: { color: '#b0b0c0' }, range: [yMin, yMax], fixedrange: false };
        var layoutRSI = JSON.parse(JSON.stringify(baseLayout));
        layoutRSI.xaxis.showticklabels = false;
        layoutRSI.yaxis = { gridcolor: '#4a4a6a', tickfont: { color: '#b0b0c0' }, title: { text: 'RSI', font: { color: '#e0e0e0', size: 10 } }, range: [0, 100], fixedrange: false };
        rsiTrace.yaxis = 'y'; rsiOverbought.yaxis = 'y'; rsiOversold.yaxis = 'y';
        var layoutStoch = JSON.parse(JSON.stringify(baseLayout));
        layoutStoch.xaxis.showticklabels = false;
        layoutStoch.yaxis = { gridcolor: '#4a4a6a', tickfont: { color: '#b0b0c0' }, title: { text: 'Stoch', font: { color: '#e0e0e0', size: 10 } }, range: [0, 100], fixedrange: false };
        stochKTrace.yaxis = 'y'; stochDTrace.yaxis = 'y'; stochOverbought.yaxis = 'y'; stochOversold.yaxis = 'y';
        var layoutMACD = JSON.parse(JSON.stringify(baseLayout));
        layoutMACD.margin.b = 60;
        layoutMACD.yaxis = { gridcolor: '#4a4a6a', tickfont: { color: '#b0b0c0' }, title: { text: 'MACD', font: { color: '#e0e0e0', size: 10 } }, fixedrange: false };
        macdLineTrace.yaxis = 'y'; macdSignalTrace.yaxis = 'y'; macdHistogramTrace.yaxis = 'y';
        Promise.all([
            Plotly.newPlot('chartPrice', [candleTrace, sma200Trace, upperTrace, sma50Trace, sma20Trace, lowerTrace], layoutPrice, config),
            Plotly.newPlot('chartRSI', [rsiOverbought, rsiOversold, rsiTrace], layoutRSI, config),
            Plotly.newPlot('chartStoch', [stochOverbought, stochOversold, stochKTrace, stochDTrace], layoutStoch, config),
            Plotly.newPlot('chartMACD', [macdHistogramTrace, macdLineTrace, macdSignalTrace], layoutMACD, config)
        ]).then(function() {
            var chartPriceEl = document.getElementById('chartPrice');
            var chartRSIEl = document.getElementById('chartRSI');
            var chartStochEl = document.getElementById('chartStoch');
            var chartMACDEl = document.getElementById('chartMACD');
            var isSyncing = false;
            function syncCharts(sourceChart, targetCharts) {
                if (!sourceChart || !sourceChart.on) return;
                sourceChart.on('plotly_relayout', function(event) {
                    if (isSyncing) return; var update = {}; var hasXUpdate = false;
                    for (var key in event) { if (key.startsWith('xaxis')) { update[key] = event[key]; hasXUpdate = true; } }
                    if (hasXUpdate) {
                        isSyncing = true;
                        Promise.all(targetCharts.map(function(chart) { return chart ? Plotly.relayout(chart, update) : null; }).filter(Boolean)).then(function() { isSyncing = false; }).catch(function() { isSyncing = false; });
                    }
                });
            }
            syncCharts(chartPriceEl, [chartRSIEl, chartStochEl, chartMACDEl]);
            syncCharts(chartRSIEl, [chartPriceEl, chartStochEl, chartMACDEl]);
            syncCharts(chartStochEl, [chartPriceEl, chartRSIEl, chartMACDEl]);
            syncCharts(chartMACDEl, [chartPriceEl, chartRSIEl, chartStochEl]);
            [chartPriceEl, chartRSIEl, chartStochEl, chartMACDEl].forEach(function(el) {
                if (!el) return;
                el.addEventListener('wheel', function(e) {
                    if (e.altKey) {
                        e.preventDefault();
                        var fullLayout = el._fullLayout;
                        if (!fullLayout || !fullLayout.yaxis) return;
                        var range = fullLayout.yaxis.range, start = range[0], end = range[1];
                        var center = (start + end) / 2, height = end - start;
                        var zoomFactor = e.deltaY > 0 ? 1.1 : 0.9;
                        var newHeight = height * zoomFactor;
                        Plotly.relayout(el, { 'yaxis.range': [center - newHeight / 2, center + newHeight / 2] });
                    }
                }, { passive: false });
            });
            var resizeObserver = new ResizeObserver(function() {
                if (chartPriceEl) Plotly.Plots.resize(chartPriceEl);
                if (chartRSIEl) Plotly.Plots.resize(chartRSIEl);
                if (chartStochEl) Plotly.Plots.resize(chartStochEl);
                if (chartMACDEl) Plotly.Plots.resize(chartMACDEl);
            });
            resizeObserver.observe(document.getElementById('mainWrapper'));
            if (chartPriceEl && chartPriceEl.on) {
                chartPriceEl.on('plotly_click', function(data) {
                    var ctrlKeyPressed = data.event && (data.event.ctrlKey || data.event.metaKey);
                    if (ctrlKeyPressed) {
                        var point = data.points[0];
                        var yAxis = chartPriceEl._fullLayout.yaxis;
                        var mouseY = data.event.offsetY !== undefined ? data.event.offsetY : data.event.layerY;
                        var exactY = yAxis.p2d(mouseY - yAxis._offset);
                        if (!mouseDownPoint) {
                            point.resolvedY = exactY; mouseDownPoint = point;
                            errorMsg.textContent = 'Click again for second point';
                            Plotly.relayout(chartPriceEl, { shapes: [{ type: 'line', xref: 'x', yref: 'y', x0: mouseDownPoint.x, y0: mouseDownPoint.resolvedY, x1: mouseDownPoint.x, y1: mouseDownPoint.resolvedY, line: { color: '#9c27b0', width: 2 } }], annotations: [] });
                        } else {
                            var secondPoint = point; secondPoint.resolvedY = exactY;
                            addFibonacciLevels(mouseDownPoint, secondPoint, visibleDates, visibleCloses, chartPriceEl);
                            mouseDownPoint = null; errorMsg.textContent = 'Fibonacci levels added successfully';
                        }
                    }
                });
            }
        });
    }

    var mouseDownPoint = null;

    function addFibonacciLevels(start, end, visibleDates, visibleCloses, chartPriceEl) {
        if (!start || !end) return;
        var startY = parseFloat(start.resolvedY), endY = parseFloat(end.resolvedY);
        var shapes = [], annotations = [];
        var fibLevels = [0, 23.6, 38.2, 50, 61.8, 100];
        var prices = fibLevels.map(function(level) { return { level: level, price: endY - (endY - startY) * (level / 100) }; });
        prices.sort(function(a, b) { return b.price - a.price; });
        var regionColors = ['rgba(255, 0, 0, 0.15)', 'rgba(255, 128, 0, 0.15)', 'rgba(255, 255, 0, 0.15)', 'rgba(128, 255, 0, 0.15)', 'rgba(0, 255, 0, 0.15)'];
        var firstDate = visibleDates[0], lastDate = visibleDates[visibleDates.length - 1];
        for (var i = 0; i < prices.length - 1; i++) {
            shapes.push({ type: 'rect', xref: 'x', yref: 'y', x0: firstDate, y0: prices[i].price, x1: lastDate, y1: prices[i+1].price, fillcolor: regionColors[i], line: { width: 0 }, layer: 'below' });
        }
        prices.forEach(function(item) {
            shapes.push({ type: 'line', xref: 'x', yref: 'y', x0: firstDate, y0: item.price, x1: lastDate, y1: item.price, line: { color: '#9c27b0', width: 1, dash: 'dash' } });
            annotations.push({ xref: 'x', yref: 'y', x: lastDate, y: item.price, text: item.level + '%', showarrow: false, font: { color: '#9c27b0', size: 12 }, xanchor: 'right', yanchor: 'bottom' });
        });
        shapes.push({ type: 'line', xref: 'x', yref: 'y', x0: start.x, y0: startY, x1: end.x, y1: endY, line: { color: '#9c27b0', width: 2 } });
        Plotly.relayout(chartPriceEl, { shapes: shapes, annotations: annotations });
    }
});
    </script>
</body>
</html>"""


# ---------------------------------------------------------------------------
# Flask application
# ---------------------------------------------------------------------------

app = Flask(__name__)
CORS(app, origins=['http://127.0.0.1:5000', 'http://localhost:5000'])


@app.route('/')
def index():
    """Serve the single-file application."""
    return HTML


@app.route('/api/stock/<symbol>')
def get_stock_data(symbol):
    """Return OHLCV candles for *symbol*.

    Query params
    ------------
    period : '5y' | '10y' | '15y' | 'max'  (default '5y')
    """
    allowed_periods = {'5y': '5y', '10y': '10y', '15y': '15y', 'max': 'max'}
    period = request.args.get('period', '5y').lower()
    period = allowed_periods.get(period, '5y')

    try:
        ticker = yf.Ticker(symbol)
        hist = ticker.history(period=period, interval='1d')

        if hist.empty:
            return jsonify({'error': 'No data found for symbol'}), 404

        candles = []
        for date, row in hist.iterrows():
            candles.append({
                'date': date.strftime('%Y-%m-%d'),
                'open': round(float(row['Open']), 2),
                'close': round(float(row['Close']), 2),
                'high': round(float(row['High']), 2),
                'low': round(float(row['Low']), 2),
            })
        return jsonify(candles)
    except Exception as exc:
        return jsonify({'error': str(exc)}), 500


@app.route('/api/stock_info/<symbol>')
def get_stock_info(symbol):
    """Return company metadata for *symbol*."""
    try:
        ticker = yf.Ticker(symbol)
        info = ticker.info
        if not info or ('regularMarketPrice' not in info and 'previousClose' not in info and 'longName' not in info):
            return jsonify({'error': 'No substantial company information found'}), 404
        return jsonify(info)
    except Exception as exc:
        return jsonify({'error': str(exc)}), 500


@app.route('/api/search')
def search_tickers():
    """Yahoo Finance ticker autocomplete."""
    query = request.args.get('q', '').strip()
    if len(query) < 2:
        return jsonify([])

    try:
        search_obj = yf.Search(query)
        quotes = getattr(search_obj, 'quotes', [])
        results = []
        for q in quotes:
            sym = q.get('symbol')
            if sym:
                results.append({
                    'symbol': sym,
                    'shortname': q.get('shortname', ''),
                    'longname': q.get('longname', ''),
                    'exchange': q.get('exchDisp', q.get('exchange', '')),
                    'type': q.get('typeDisp', q.get('quoteType', '')),
                })
        return jsonify(results)
    except Exception:
        return jsonify([]), 500


@app.route('/api/fear_and_greed')
def get_fear_and_greed_index():
    """Return the CNN Fear & Greed Index."""
    try:
        fg = get_fear_and_greed()
        return jsonify({
            'value': fg.value,
            'description': fg.description,
            'last_update': fg.last_update.isoformat(),
        })
    except Exception as exc:
        return jsonify({'error': str(exc)}), 500


if __name__ == '__main__':
    print()
    print('  \U0001F680  Stock Candlestick Chart')
    print('  Open http://127.0.0.1:5000 in your browser')
    print()
    app.run(debug=False, host='127.0.0.1', port=5000)
