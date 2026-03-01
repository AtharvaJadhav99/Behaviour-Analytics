({
    loadMetrics: function(component) {
        var action = component.get("c.getCoverageMetrics");
        action.setCallback(this, function(response) {
            component.set("v.isLoading", false);
            var state = response.getState();
            if (state === "SUCCESS") {
                var data = response.getReturnValue() || {};
                component.set("v.totalFacilities", data.totalFacilities || 0);
                component.set("v.oregonFacilities", data.oregonFacilities || 0);
                component.set("v.oregonMatCoverage", data.oregonMatCoverage || 0);
                component.set("v.errorMessage", "");
                return;
            }

            var message = "Failed to load live metrics.";
            var errors = response.getError();
            if (errors && errors[0] && errors[0].message) {
                message = errors[0].message;
            }
            component.set("v.errorMessage", message);
        });
        $A.enqueueAction(action);
    }
})
