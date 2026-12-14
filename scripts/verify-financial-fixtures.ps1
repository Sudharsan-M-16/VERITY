# Invoked by verify-local.ps1 inside its disposable PostgreSQL project.
[CmdletBinding()]
param([Parameter(Mandatory)][ValidatePattern('^\.local/verity-check-[a-f0-9]{10}$')][string]$RunDirectory)
$ErrorActionPreference = 'Stop'
if (!$env:VERITY_IT_ADMIN_JDBC_URL -or !(Test-Path "$RunDirectory/compose.override.yml") -or (Test-Path 'target')) {
    throw 'Use verify-local.ps1 -FinancialFixturesOnly in a fresh source archive.'
}
$units = 'PayoutPolicyTest','SubsetRecommendationTest','QueueMetricsTest'
$methods = @(
    'launchesPackagedWorkerAndProcessesDurableReceipt'
    'exactReferencesRequireAgreementAndNeverMatchEqualAmountAlone'
    'distinctEconomicEffectsAndWorkedBalances'
    'explicitSplitAllocatesEachDistinctBankLineOnce'
    'payoutShortfallMatchesHandCalculatedAdjustmentTotals'
    'lateParentRefundCapAndLinkedReversals'
    'reversedDeliveryIntoSeparateDatabaseConverges'
    'competingWorkersCannotExceedAParentCapture'
    'concurrentIdenticalEventsHaveOneIdentityAndEffect'
    'v5UpgradeMaterializesLegacyPaymentEvidenceWithoutChangingReceipts'
    'populatedV12UpgradePreservesAutomaticOwnershipAndHistory'
    'migratedManualOwnershipIsReleasedAndReacquiredByIndependentWorkers'
    'paymentCaseHistoryTracksCutoffLateEvidenceAndAmbiguity'
    'cutoffAndLateEvidenceRetainCaseHistoryAndAmbiguityClearsAllocations'
    'reportKeepsItsSnapshotWhenARecordedDecisionCommitsMidRequest'
    'cancellationWaitsForInFlightCompletionAndCannotOverwriteIt'
    'processDeathDuringScopedOutcomeLeavesRunForAnotherProcess'
    'interruptedRecomputationClaimRecoversWithoutFinancialWrites'
    'ndjsonRetryAfterSecondRowStorageFailurePreservesCommittedPrefix'
    'databaseDisconnectDuringJournalWriteLeavesDurableReceiptAndNoEffect'
    'serializableWorkerRestartsTheWholeBatchAfterSnapshotFailure'
    'workerBatchRollsBackAllEntriesOnNonRetryableJournalFailure'
    'realProcessDeathBeforeCommitRollsBackAndSecondWorkerRecovers'
    'clientDisconnectAfterSendCanRecoverTheDurableReceipt'
)
'SCOPED financial fixtures only. Full release regression remains a separate requirement.' |
    Tee-Object "$RunDirectory/scope.txt"
.\mvnw.cmd -B -ntp "-Dtest=$($units -join ',')" "-Dit.test=VerityPostgresIT#$($methods -join '+')" verify 2>&1 |
    Tee-Object "$RunDirectory/maven-financial.log"
if ($LASTEXITCODE) { throw 'Financial Maven verification failed' }

# A renamed test can disappear silently from a multi-method Maven selector.
foreach ($suite in ($units + 'VerityPostgresIT')) {
    $integration = $suite -eq 'VerityPostgresIT'
    $runner = if ($integration) { 'failsafe' } else { 'surefire' }
    $report = Get-Item "target/$runner-reports/TEST-*.$suite.xml"
    [xml]$xml = Get-Content -LiteralPath $report.FullName -Raw
    $result = $xml.testsuite
    if (!$result -or [int]$result.tests -le 0 -or [int]$result.skipped -or [int]$result.errors -or [int]$result.failures) {
        throw "Missing, failed or skipped cases in $suite"
    }
    if ($integration -and (Compare-Object -CaseSensitive $methods @($result.testcase.name))) {
        throw 'Integration methods differ from the financial fixture list'
    }
    "$suite passed $($result.tests) cases" | Tee-Object "$RunDirectory/scope.txt" -Append
}
