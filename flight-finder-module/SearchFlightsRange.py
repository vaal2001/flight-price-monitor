from datetime import datetime, timedelta, date
from typing import List
import time, random
from fli.models import (
    Airport,
    DateSearchFilters,
    FlightSegment,
    MaxStops,
    PassengerInfo,
    TripType,

)
from fli.search import SearchDates
from urllib.parse import quote
from gf_search import build_tfs_multi_city

def GoogleFlightsUrl(outOrigin, outDestination, inOrigin, inDestination, outboundDate, returnDate, currency="EUR", adults=1):
    outOrigin = outOrigin.upper()
    outDestination = outDestination.upper()
    inOrigin = inOrigin.upper()
    inDestination = inDestination.upper()

    outboundDate = str(outboundDate)[:10]
    returnDate = str(returnDate)[:10]

    tfs = build_tfs_multi_city(
        segments=[
            {
                "from": outOrigin,
                "to": outDestination,
                "date": outboundDate,
            },
            {
                "from": inOrigin,
                "to": inDestination,
                "date": returnDate,
            },
        ],
        adults=adults,
    )

    return f"https://www.google.com/travel/flights/search?tfs={tfs}&hl=en&curr={quote(currency)}"

def SearchFlightsRange(
    out_origins: List[str],
    out_destinations: List[str],
    in_origins: List[str],
    in_destinations: List[str],
    dateFrom: str,
    dateTo: str,
    minDays: int,
    maxDays: int,
    adults: int = 1,
    roundtrip: bool = True,
    directOnly: bool = False,
    maxRetries: int = 4
) -> List[dict]:
    allResults = []

    def getAirport(code: str):
        try:
            return getattr(Airport, code.upper())
        except AttributeError:
            raise ValueError(f"Unknown airport code: {code}")

    outOriginAirports = [getAirport(code) for code in out_origins]
    outDestinationAirports = [getAirport(code) for code in out_destinations]
    inOriginAirports = [getAirport(code) for code in in_origins]
    inDestinationAirports = [getAirport(code) for code in in_destinations]

    start = datetime.strptime(dateFrom, "%Y-%m-%d").date()
    end = datetime.strptime(dateTo, "%Y-%m-%d").date()

    def dateChunks(startDate, endDate, chunkSize=90):
        current = startDate
        while current <= endDate:
            chunkEnd = min(current + timedelta(days=chunkSize - 1), endDate)
            yield current, chunkEnd
            current = chunkEnd + timedelta(days=1)

    def isRetryableError(error):
        errorText = str(error).lower()
        retryableMessages = [
            "429",
            "rate limit",
            "too many requests",
            "timeout",
            "timed out",
            "connection",
            "temporarily unavailable",
            "service unavailable",
            "502",
            "503",
            "504",
        ] 

        return any(message in errorText for message in retryableMessages)

    def searchWithRetry(filters, routeDescription):
        print(f"Search: {filters}")
        for attempt in range(maxRetries + 1):
            try:
                search = SearchDates()
                print(f"Search: {filters}")

                return search.search(
                    filters,
                    currency="EUR",
                    language="en",
                    country="NL",
                ) or []

            except Exception as e:
                errorText = str(e).lower()

                if not isRetryableError(e):
                    raise

                if attempt >= maxRetries:
                    print(
                        f"Failed after {maxRetries} retries: "
                        f"{routeDescription}"
                    )
                    raise

                isRateLimited = "429" in errorText or "too many requests" in errorText

                if isRateLimited:
                    # Much longer cooldown for rate limits.
                    baseDelay = min(1800, 300 * (2 ** attempt))
                else:
                    baseDelay = min(300, 30 * (2 ** attempt))

                delay = baseDelay + random.uniform(10, 60)

                print(f"Temporary error: {e}")
                print(
                    f"Waiting {delay:.1f} seconds before retry "
                    f"({attempt + 1}/{maxRetries})..."
                )

                time.sleep(delay)

        return []

    for outOrigin in outOriginAirports:
        for outDestination in outDestinationAirports:
            for inOrigin in inOriginAirports:
                for inDestination in inDestinationAirports:
                    for tripDays in range(minDays, maxDays + 1):
                        for chunkStart, chunkEnd in dateChunks(start, end):
                            routeDescription = f"{outOrigin.name} -> {outDestination.name} & {inOrigin.name} -> {inDestination.name} ({tripDays} days, {chunkStart} to {chunkEnd})"

                            print(f"Fetching {routeDescription}")

                            filters = DateSearchFilters(
                                passenger_info=PassengerInfo(adults=adults),
                                flight_segments=[
                                    FlightSegment(
                                        departure_airport=[[outOrigin, 0]],
                                        arrival_airport=[[outDestination, 0]],
                                        travel_date=chunkStart.strftime("%Y-%m-%d"),
                                    )
                                ],
                                from_date=chunkStart.strftime("%Y-%m-%d"),
                                to_date=chunkEnd.strftime("%Y-%m-%d"),
                            )

                            if roundtrip:
                                returnDate = chunkStart + timedelta(days=tripDays)

                                filters.flight_segments.append(
                                    FlightSegment(
                                        departure_airport=[[inOrigin, 0]],
                                        arrival_airport=[[inDestination, 0]],
                                        travel_date=returnDate.strftime("%Y-%m-%d"),
                                    )
                                )

                                filters.trip_type = TripType.ROUND_TRIP
                                filters.duration = tripDays

                            if directOnly:
                                filters.stops = MaxStops.NON_STOP

                            try:
                                time.sleep(random.uniform(3.0, 5.5))
                                results = searchWithRetry(filters, routeDescription)

                                print(f"Returned {len(results)} results for {outOrigin.name} -> {outDestination.name} & {inOrigin.name} -> {inDestination.name}")

                                for result in results:
                                    dateValues = getattr(result, "date", None)

                                    if isinstance(dateValues, (list, tuple)):
                                        outbound = str(dateValues[0]) if len(dateValues) > 0 else None
                                        ret = str(dateValues[1]) if len(dateValues) > 1 else None
                                    else:
                                        outbound = str(dateValues) if dateValues else None
                                        ret = str(getattr(result, "return_date", None))

                                    allResults.append({
                                        "outOrigin": outOrigin.name,
                                        "outDestination": outDestination.name,
                                        "inOrigin": inOrigin.name,
                                        "inDestination": inDestination.name,
                                        "outboundDate": outbound,
                                        "returnDate": ret,
                                        "tripDays": tripDays,
                                        "price": result.price,
                                        "currency": getattr(result, "currency", "EUR"),
                                        "url": GoogleFlightsUrl(outOrigin=outOrigin.name, outDestination=outDestination.name, inOrigin=inOrigin.name, inDestination=inDestination.name, outboundDate=outbound, returnDate=ret, currency=getattr(result, "currency", "EUR")),
                                    })
                            except Exception as e:
                                print(f"Permanent failure for {routeDescription}: {e}")
                                continue

    allResults.sort(key=lambda x: x["price"] if x["price"] is not None else 999999)
    return allResults

if __name__ == "__main__":
    flights = SearchFlightsRange(
        origins=["EIN", "RTM", "AMS"],
        destinations=["ATH"],
        returns=["EIN", "RTM", "AMS"],
        dateFrom=date.today().strftime("%Y-%m-%d"),
        dateTo=(date.today() + timedelta(days=179)).strftime("%Y-%m-%d"),
        minDays=3,
        maxDays=7,
        adults=1,
        roundtrip=True,
        directOnly=True,
        maxRetries=4,
    )

    for flight in reversed(flights):
        print(f'{flight["origin"]} -> {flight["destination"]} ({flight["outboundDate"]}) + {flight["destination"]} -> {flight["originReturn"]} ({flight["returnDate"]}) [{flight["tripDays"]}]: {flight["price"]} {flight["currency"]}')
