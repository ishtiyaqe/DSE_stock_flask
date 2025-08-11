from flask import Flask, jsonify, request
import requests
from bs4 import BeautifulSoup
from datetime import datetime
from flask_cors import CORS

app = Flask(__name__)
CORS(app)  # Allow all origins


# ---------- Helpers ----------
def get_stock_details(stock):
    row_parent = stock.parent.parent
    attributes = ['LTP', 'HIGH', 'LOW', 'CLOSEP', 'YCP', 'CHANGE', 'TRADE', 'VALUE', 'VOLUME']

    obj = {}
    obj['TRADING_CODE'] = stock.get_text(strip=True)

    j = 0
    for td in row_parent.find_all("td")[1:]:
        text = td.get_text(strip=True)
        if text:
            obj[attributes[j]] = text
            j += 1
            if j >= len(attributes):
                break

    return obj

# ---------- Routes ----------
@app.route("/latest_stock_price", methods=["GET"])
def latest_stock_price():
    url = "https://www.dsebd.org/latest_share_price_scroll_l.php"
    try:
        res = requests.get(url)
        res.raise_for_status()
    except requests.RequestException as e:
        return jsonify({"error": str(e)}), 500

    soup = BeautifulSoup(res.text, "lxml")
    stocks = soup.select(".ab1")

    parsed_stocks = {
        "date": datetime.now().isoformat(),
        "stocks": []
    }

    for stock in stocks[:360]:  # match original limit
        parsed_stocks["stocks"].append(get_stock_details(stock))

    return jsonify(parsed_stocks)


@app.route("/company_list", methods=["GET"])
def company_list():
    url = "https://www.dsebd.org/datafile/quotes.txt"
    try:
        res = requests.get(url)
        res.raise_for_status()
    except requests.RequestException as e:
        return jsonify({"error": str(e)}), 500

    company_list = []
    parsed = res.text.split("\n")
    for i in range(4, len(parsed) - 1):
        parts = parsed[i].split("\t")
        if parts and len(parts[0].strip()) > 0:
            company_list.append({
                "id": i - 3,
                "name": parts[0].strip()
            })

    return jsonify(company_list)


@app.route("/company_price_data", methods=["GET"])
def company_price_data():
    name = request.args.get("name")
    type_ = request.args.get("type", "price")
    duration = request.args.get("duration", "12")

    valid_durations = ["1", "3", "6", "9", "12", "24"]
    valid_types = ["price", "vol", "trd"]

    if duration not in valid_durations or type_ not in valid_types:
        return jsonify({"error": "Invalid type or duration"}), 400

    url = f"https://www.dsebd.org/php_graph/monthly_graph.php?inst={name}&duration={duration}&type={type_}"
    try:
        res = requests.get(url)
        res.raise_for_status()
    except requests.RequestException as e:
        return jsonify({"error": str(e)}), 500

    body = res.text
    find_str = "// CSV or path to a CSV file."
    end_str = "// options go here."

    start_index = body.find(find_str) + len(find_str)
    end_index = body.find(end_str)
    csv_file = body[start_index:end_index].strip().replace("{", "")

    price_list = csv_file.split("+")
    final_list = []
    for i in range(1, len(price_list)):
        values = price_list[i].replace('"', "").strip().split("\\")[0].split(",")
        final_list.append({
            "date": values[0],
            "data": values[1]
        })

    return jsonify(final_list)


@app.route("/company_details", methods=["GET"])
def company_details():
    name = request.args.get("name")
    if not name:
        return jsonify({"error": "Missing company name"}), 400

    url = f"https://www.dsebd.org/displayCompany.php?name={name}"
    try:
        res = requests.get(url)
        res.raise_for_status()
    except requests.RequestException as e:
        return jsonify({"error": str(e)}), 500

    soup = BeautifulSoup(res.text, "lxml")
    tables = soup.select("#company")

    if len(tables) < 3:
        return jsonify({"error": "Unexpected HTML structure"}), 500

    # Market Information
    market_info_fields = ['LTP', 'CLOSEP', 'LASTUPDATE', 'DR', 'CA', 'DR2', 'CP', 'YEARLYMR', 'OP', 'DV', 'AOP', 'DT', 'YCP', 'MC']
    infos = tables[1].find_all("td")
    market_info = {}
    for i, field in enumerate(market_info_fields):
        if i < len(infos):
            market_info[field] = infos[i].get_text(strip=True)

    # Basic Information
    basic_info_fields = ['AC', 'DTD', 'PC', 'TI', 'FACEPV', 'ML', 'TOS', 'Sector']
    basic = tables[2].find_all("td")
    basic_info = {}
    for i, field in enumerate(basic_info_fields):
        if i < len(basic):
            basic_info[field] = basic[i].get_text(strip=True)

    return jsonify({"market_info": market_info, "basic_info": basic_info})


# ---------- Run ----------
if __name__ == "__main__":
    app.run(debug=True)
