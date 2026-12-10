package com.atlasfreight.routing;

import static org.junit.Assert.assertFalse;

import org.junit.Test;

public class RoutePlannerTest {
    @Test
    public void rejectsMissingOrigin() {
        assertFalse(new RoutePlanner().plan(null, "DAL", null).isValid());
    }
}
