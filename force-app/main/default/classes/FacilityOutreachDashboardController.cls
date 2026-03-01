public with sharing class FacilityOutreachDashboardController {
    private static final String LEAD_SOURCE = 'Public Treatment Directory 2024';
    private static final String MAT_FLAG = '%MAT=1%';

    public class CoverageMetrics {
        @AuraEnabled public Integer totalFacilities;
        @AuraEnabled public Integer oregonFacilities;
        @AuraEnabled public Decimal oregonMatCoverage;
    }

    @AuraEnabled(cacheable=true)
    public static CoverageMetrics getCoverageMetrics() {
        CoverageMetrics result = new CoverageMetrics();

        Integer totalFacilities = [
            SELECT COUNT()
            FROM Lead
            WHERE LeadSource = :LEAD_SOURCE
        ];

        Integer oregonFacilities = [
            SELECT COUNT()
            FROM Lead
            WHERE LeadSource = :LEAD_SOURCE
            AND (State = 'OR' OR State = 'Oregon')
        ];

        Integer oregonMatFacilities = [
            SELECT COUNT()
            FROM Lead
            WHERE LeadSource = :LEAD_SOURCE
            AND (State = 'OR' OR State = 'Oregon')
            AND Description LIKE :MAT_FLAG
        ];

        Decimal coverage = 0;
        if (oregonFacilities > 0) {
            coverage = ((Decimal)oregonMatFacilities * 100) / oregonFacilities;
            coverage = coverage.setScale(1);
        }

        result.totalFacilities = totalFacilities;
        result.oregonFacilities = oregonFacilities;
        result.oregonMatCoverage = coverage;
        return result;
    }
}
