package com.atlasfreight.routing;

import java.util.List;

public class RoutePlanner {
    public RouteResult plan(String origin, String destination, List<String> stops) {
        if (origin == null || destination == null) {
            return RouteResult.invalid("origin and destination are required");
        }
        return RouteResult.of(origin, destination, stops);
    }
}
