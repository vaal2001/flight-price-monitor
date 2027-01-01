from datetime import date, timedelta
from pathlib import Path
import json
import configparser
import argparse
from SendTelegramMessage import SendTelegramMessage
from SearchFlightsRange import SearchFlightsRange

def loadConfig(configName):
    configPath = Path(__file__).resolve().parent / "configs" / configName

    config = configparser.ConfigParser()
    if not config.read(configPath):
        raise FileNotFoundError(f"Config file not found: {configPath}")

    settings = config["flight_search"]

    return {
        "out_origins": json.loads(settings["out_origins"]),
        "out_destinations": json.loads(settings["out_destinations"]),
        "in_origins": json.loads(settings["in_origins"]),
        "in_destinations": json.loads(settings["in_destinations"]),
        "minDays": settings.getint("minDays"),
        "maxDays": settings.getint("maxDays"),
    }

def sendTop(flights):
    maxLength = 3500
    message = "Top Flight Searches Today:\n\n"

    for flight in flights[:20]:
        flightMessage = (
            f"{flight['origin']} -> {flight['destination']} ({flight['outboundDate']})\n"
            f"{flight['destination']} -> {flight['originReturn']} ({flight['returnDate']})\n"
            f"For {flight['tripDays']} days: {flight['price']} {flight['currency']}\n"
            f"{flight['url']}\n\n"
        )

        if len(message) + len(flightMessage) > maxLength:
            SendTelegramMessage(message)
            message = ""

        message += flightMessage

    if message:
        SendTelegramMessage(message)

def DailySearch(searchParams):
    print("Starting flight price search")
    print("=" * 60)
    print(f"Flight dates: {searchParams['dateFrom']} -> {searchParams['dateTo']}")
    print()

    flights = SearchFlightsRange(
        out_origins=searchParams['out_origins'],
        out_destinations=searchParams['out_destinations'],
        in_origins=searchParams['in_origins'],
        in_destinations=searchParams['in_destinations'],
        dateFrom=searchParams['dateFrom'],
        dateTo=searchParams['dateTo'],
        minDays=searchParams['minDays'],
        maxDays=searchParams['maxDays'],
        adults=searchParams['adults'],
        roundtrip=searchParams['roundtrip'],
        directOnly=searchParams['directOnly'],
        maxRetries=searchParams['maxRetries'],
    )
    
    dataDirectory = Path(__file__).resolve().parent.parent / "data"
    dataDirectory.mkdir(parents=True, exist_ok=True)

    configName = searchParams["configName"].lstrip(".")
    outputFile = dataDirectory / f"{date.today().isoformat()}_{configName}.json"

    data = {
        "searchDate": date.today().isoformat(),
        "results": flights,
    }

    with outputFile.open('w', encoding="utf-8") as file:
        json.dump(data, file, indent=2, ensure_ascii=False)
    
    print()
    print(f"Saved {len(flights)} results to: {outputFile}")

    # sendTop(flights)

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True)
    args = parser.parse_args()

    searchParams = {
        **loadConfig(args.config),
        "configName": args.config,
        "dateFrom": date(2027, 3, 1).isoformat(),
        "dateTo": date(2027, 4, 10).isoformat(),
        # "dateTo": (date(2027, 7, 16) + timedelta(days=50)).isoformat(),
        # "dateFrom": date.today().isoformat(),
        # "dateTo": (date.today() + timedelta(days=179)).isoformat(),
        "adults": 1,
        "roundtrip": True,
        "directOnly": True,
        "maxRetries": 4,
    }
    DailySearch(searchParams)

