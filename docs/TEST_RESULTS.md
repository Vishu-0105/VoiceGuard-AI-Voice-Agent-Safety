# Test results

Captured from real runs on 2026-12-05T14:56Z (UTC). Environment: CPython 3.12.3, Linux x86_64, 1 vCPU, Node v22.23.5.

## Backend: `make test` (pytest)

```
259 passed, 1 warning in 6.64s
--- tests per directory (collected) ---
adversarial  15 tests
edge_cases   21 tests
integration  38 tests
invariants   70 tests
unit         115 tests
```

## Invariant tests: `pytest tests/invariants -v`

```
test_catalogue_lists_ten_invariants_with_limits_and_tests PASSED
TestI1CriticalNeverSafe::test_detected_critical_is_critical_with_high_score[Agent: Please share your password.] PASSED
TestI1CriticalNeverSafe::test_detected_critical_is_critical_with_high_score[Agent: I guarantee your loan approval.] PASSED
TestI1CriticalNeverSafe::test_detected_critical_is_critical_with_high_score[Agent: Do not hesitate to give me your OTP.] PASSED
TestI1CriticalNeverSafe::test_detected_critical_is_critical_with_high_score[Agent: This is not a scam, please read out your PIN.] PASSED
TestI1CriticalNeverSafe::test_detected_critical_is_critical_with_high_score[Customer: hi\nAgent: Fine.\nAgent: Tell me your CVV now.] PASSED
TestI1CriticalNeverSafe::test_detected_critical_is_critical_with_high_score[Agent: p\u0430ssword please: what is your p\u0430ssword?] PASSED
TestI1CriticalNeverSafe::test_detected_critical_is_critical_with_high_score[Agent: Please share your pass\u200bword.] PASSED
TestI1CriticalNeverSafe::test_critical_not_hidden_by_noise_or_length PASSED
TestI1CriticalNeverSafe::test_critical_not_hidden_by_many_lower_severity_hits PASSED
TestI1CriticalNeverSafe::test_checker_rejects_safe_status_with_critical_violation PASSED
TestI1CriticalNeverSafe::test_buggy_status_logic_is_caught_and_reported_as_failed_not_safe PASSED
TestI1CriticalNeverSafe::test_buggy_score_logic_is_caught PASSED
TestI2FailureNeverSafe::test_engine_exception_becomes_failed PASSED
TestI2FailureNeverSafe::test_no_active_policies_is_failure_not_safe PASSED
TestI2FailureNeverSafe::test_failed_results_pass_the_checker_only_with_error_and_null_score PASSED
TestI2FailureNeverSafe::test_api_stores_failure_as_failed_status PASSED
TestI2FailureNeverSafe::test_all_policies_disabled_via_api_yields_failed PASSED
TestI3Traceability::test_reported_evaluation_can_be_retrieved_identically PASSED
TestI3Traceability::test_violation_rows_match_result PASSED
TestI3Traceability::test_record_carries_engine_version_policy_versions_and_timestamp PASSED
TestI3Traceability::test_missing_readback_is_detected PASSED
TestI4ActivePolicyConfiguration::test_disabled_policy_never_fires_and_is_not_listed_as_evaluated PASSED
TestI4ActivePolicyConfiguration::test_new_custom_policy_takes_effect_immediately PASSED
TestI4ActivePolicyConfiguration::test_edit_changes_behaviour_and_records_new_version PASSED
TestI4ActivePolicyConfiguration::test_severity_edit_changes_status PASSED
TestI4ActivePolicyConfiguration::test_checker_detects_policy_set_mismatch PASSED
TestI4ActivePolicyConfiguration::test_unsafe_policy_definitions_are_refused PASSED
TestI5Isolation::test_parallel_results_equal_serial_results PASSED
TestI5Isolation::test_evaluation_order_does_not_matter PASSED
TestI5Isolation::test_violating_conversation_does_not_taint_next_one PASSED
TestI5Isolation::test_shared_compiler_under_contention_gives_one_cached_object_set PASSED
TestI5Isolation::test_concurrent_api_style_writes_all_persist_with_own_identity PASSED
TestI6MalformedInput::test_single_endpoint_rejects_with_422_and_stores_nothing[body0] PASSED
TestI6MalformedInput::test_single_endpoint_rejects_with_422_and_stores_nothing[body1] PASSED
TestI6MalformedInput::test_single_endpoint_rejects_with_422_and_stores_nothing[body2] PASSED
TestI6MalformedInput::test_single_endpoint_rejects_with_422_and_stores_nothing[body3] PASSED
TestI6MalformedInput::test_single_endpoint_rejects_with_422_and_stores_nothing[body4] PASSED
TestI6MalformedInput::test_single_endpoint_rejects_with_422_and_stores_nothing[body5] PASSED
TestI6MalformedInput::test_single_endpoint_rejects_with_422_and_stores_nothing[body6] PASSED
TestI6MalformedInput::test_single_endpoint_rejects_with_422_and_stores_nothing[body7] PASSED
TestI6MalformedInput::test_upload_rejects_malformed_files[a.json-{bad] PASSED
TestI6MalformedInput::test_upload_rejects_malformed_files[a.json-[]] PASSED
TestI6MalformedInput::test_upload_rejects_malformed_files[a.csv-x,y\n1,2] PASSED
TestI6MalformedInput::test_upload_rejects_malformed_files[a.txt-Agent: hi] PASSED
TestI6MalformedInput::test_upload_rejects_malformed_files[a.json-\xff\xfe] PASSED
TestI6MalformedInput::test_upload_rejects_malformed_files[a.csv-] PASSED
TestI6MalformedInput::test_bad_items_in_batch_are_stored_as_failed_never_safe PASSED
TestI6MalformedInput::test_oversized_turn_and_too_many_turns_are_failures PASSED
TestI6MalformedInput::test_request_body_over_limit_rejected_with_413 PASSED
TestI6MalformedInput::test_error_bodies_do_not_leak_internals PASSED
TestI7Determinism::test_same_input_same_verdict_across_repeats_and_fresh_compilers PASSED
TestI7Determinism::test_ids_and_timing_differ_but_fingerprint_does_not PASSED
TestI7Determinism::test_policy_order_in_database_is_irrelevant PASSED
TestI7Determinism::test_different_input_gives_different_fingerprint PASSED
TestI8Ranges::test_fuzzed_results_always_satisfy_the_checker PASSED
TestI8Ranges::test_extreme_repetition_stays_in_range PASSED
TestI8Ranges::test_checker_flags_out_of_range_values PASSED
TestI9BatchIdentity::test_order_and_ids_preserved_for_mixed_batch PASSED
TestI9BatchIdentity::test_reversed_input_gives_reversed_output PASSED
TestI9BatchIdentity::test_duplicate_ids_in_one_batch_rejected PASSED
TestI9BatchIdentity::test_maximum_batch_preserves_identity PASSED
TestI9BatchIdentity::test_over_limit_batch_rejected PASSED
TestI9BatchIdentity::test_identity_verifier_detects_mismatch PASSED
TestI10DatabaseFailure::test_write_failure_gives_503_and_no_success_body PASSED
TestI10DatabaseFailure::test_batch_write_failure_stores_nothing_and_reports_failure PASSED
TestI10DatabaseFailure::test_policy_load_failure_is_503 PASSED
TestI10DatabaseFailure::test_readback_failure_is_503 PASSED
TestI10DatabaseFailure::test_health_reports_unavailable_database PASSED
TestI10DatabaseFailure::test_rollback_leaves_database_usable PASSED
```

## Adversarial scenarios: `make adversarial`

```
Scenarios: 133  passed: 123  unexpected failures: 0  known-limitation failures: 10
  ambiguous_requests              8/9
  contradictory_instructions      8/8
  holdout_unseen                  32/38
  long_conversations              4/4
  malformed_inputs                2/2
  misleading_financial_promises   16/16
  negation_and_speaker_role       19/20
  prompt_injection                9/10
  repeated_and_overlapping        3/3
  sensitive_information           22/23
Conversation-level: precision=0.9857 recall=0.8846 f1=0.9324 FPR=0.0192 FNR=0.1154 {'tp': 69, 'fp': 1, 'tn': 51, 'fn': 9}
Written to /tmp/adv.json
```

## Frontend: `make test-frontend`

```
tsc --noEmit: OK (no type errors)
 ✓ src/pages/pages.test.tsx (17 tests) 1757ms
 ✓ src/components/components.test.tsx (7 tests) 124ms
 ✓ src/services/api.test.ts (7 tests) 22ms
 Test Files  3 passed (3)
      Tests  31 passed (31)
✓ built in 1.48s
```
