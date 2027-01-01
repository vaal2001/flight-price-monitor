import type { assignLanes } from "../pages/trips-overview/utils/tripsOverviewUtils";

export type Trip = {
    outOrigin: string;
    outDestination: string;
    inOrigin: string;
    inDestination: string;
    outbound: Date;
    inbound: Date;
    days: number;
    price: number;
    currency: string;
    url: string;
}

export type Timeline = {
    lanes: (ReturnType<typeof assignLanes>[number] & {
        left: number;
        width: number;
    })[];
    laneCount: number;
};

export type SearchedTrip = {
    searchDate: Date;
    trip: Trip;
};

export type StarredTrip = {
    outOrigin: string;
    outDestination: string;
    inOrigin: string;
    inDestination: string;
    outbound: Date;
    days: number;
};
