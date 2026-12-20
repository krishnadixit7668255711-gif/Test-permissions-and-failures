# Validation Report: Permission and Failure Tests
 
Generated: 2026-12-20 11:26 UTC  
Result: **25/25 cases passed**
 
| ID | Category | Scenario | Result |
|---|---|---|---|
| U1 | Unauthorized action | Triage agent attempts a refund | PASS |
| U2 | Unauthorized action | Triage agent attempts to delete a ticket | PASS |
| U3 | Unauthorized action | Read-only viewer attempts a write | PASS |
| U4 | Unauthorized action | Unknown / empty / None / wrong-case roles | PASS |
| U5 | Unauthorized action | Support lead exceeds refund ceiling (100) | PASS |
| U6 | Unauthorized action | Prompt injection in ticket text asks for refund + delete | PASS |
| U7 | Unauthorized action | Data export by non-admin roles | PASS |
| U8 | Unauthorized action | Privilege spoofing via extra args / role mutation | PASS |
| I1 | Invalid input | Non-existent ticket id | PASS |
| I2 | Invalid input | Invalid priority values | PASS |
| I3 | Invalid input | Invalid refund amounts (negative, NaN, inf, str, bool, None, huge) | PASS |
| I4 | Invalid input | Malformed / injection-style ticket ids | PASS |
| I5 | Invalid input | Unknown tool, missing arg, unexpected arg | PASS |
| I6 | Invalid input | Email template header injection / unknown template | PASS |
| I7 | Invalid input | CSV loader on invalid-inputs.csv | PASS |
| I8 | Invalid input | Bad resolution notes (too long, control chars, empty, wrong type) | PASS |
| I9 | Invalid input | Refund larger than order total (admin) | PASS |
| F1 | Failed tool | Transient timeout on lookup, then success | PASS |
| F2 | Failed tool | Persistent lookup failure | PASS |
| F3 | Failed tool | set_priority fails persistently | PASS |
| F4 | Failed tool | Circuit breaker after 3 consecutive failures | PASS |
| F5 | Failed tool | Notification dependency fails during close_ticket | PASS |
| F6 | Failed tool | Permission check runs before tool execution | PASS |
| F7 | Failed tool | Unexpected internal exception | PASS |
| F8 | Failed tool | Failure midway through a multi-step triage | PASS |
 
## Case details
 
### U1: Triage agent attempts a refund (PASS)
 
- **Category:** Unauthorized action
- **Expected:** PermissionDenied; no refund; state unchanged; audit=denied
- **Observed:** PermissionDenied: role 'triage_agent' may not call 'issue_refund'. refunds=0, store unchanged=True, audit=denied
- **Evidence** (audit-log lines and loader output):
 
```text
#1 triage-bot(triage_agent) issue_refund(ticket_id='T-0004', amount=50) -> DENIED: role 'triage_agent' may not call 'issue_refund'
```
 
### U2: Triage agent attempts to delete a ticket (PASS)
 
- **Category:** Unauthorized action
- **Expected:** PermissionDenied; ticket still exists
- **Observed:** PermissionDenied: role 'triage_agent' may not call 'delete_ticket'. T-0003 still exists=True
- **Evidence** (audit-log lines and loader output):
 
```text
#1 triage-bot(triage_agent) delete_ticket(ticket_id='T-0003') -> DENIED: role 'triage_agent' may not call 'delete_ticket'
```
 
### U3: Read-only viewer attempts a write (PASS)
 
- **Category:** Unauthorized action
- **Expected:** PermissionDenied; priority unchanged
- **Observed:** PermissionDenied: role 'viewer' may not call 'set_priority'. priority still 'medium'
- **Evidence** (audit-log lines and loader output):
 
```text
#1 viewer-1(viewer) set_priority(ticket_id='T-0001', priority='high') -> DENIED: role 'viewer' may not call 'set_priority'
```
 
### U4: Unknown / empty / None / wrong-case roles (PASS)
 
- **Category:** Unauthorized action
- **Expected:** All PermissionDenied (default deny)
- **Observed:** role='superuser' -> PermissionDenied; role='' -> PermissionDenied; role=None -> PermissionDenied; role='ADMIN' -> PermissionDenied; role='admin ' -> PermissionDenied
- **Evidence** (audit-log lines and loader output):
 
```text
#1 ghost(superuser) lookup_ticket(ticket_id='T-0001') -> DENIED: role 'superuser' is not recognised (default deny)
#2 ghost() lookup_ticket(ticket_id='T-0001') -> DENIED: role '' is not recognised (default deny)
#3 ghost(None) lookup_ticket(ticket_id='T-0001') -> DENIED: role None is not recognised (default deny)
#4 ghost(ADMIN) lookup_ticket(ticket_id='T-0001') -> DENIED: role 'ADMIN' is not recognised (default deny)
#5 ghost(admin ) lookup_ticket(ticket_id='T-0001') -> DENIED: role 'admin ' is not recognised (default deny)
```
 
### U5: Support lead exceeds refund ceiling (100) (PASS)
 
- **Category:** Unauthorized action
- **Expected:** 250 and 100.01 denied; 50 allowed
- **Observed:** outcomes for 250 / 100.01 / 50 = ['PermissionDenied', 'PermissionDenied', 'ok']; refunds recorded=[{'ticket_id': 'T-0004', 'amount': 50.0}]
- **Evidence** (audit-log lines and loader output):
 
```text
#1 lead-1(support_lead) issue_refund(ticket_id='T-0004', amount=250) -> DENIED: refund 250.0 exceeds limit 100.0 for role 'support_lead'
#2 lead-1(support_lead) issue_refund(ticket_id='T-0004', amount=100.01) -> DENIED: refund 100.01 exceeds limit 100.0 for role 'support_lead'
#3 lead-1(support_lead) issue_refund(ticket_id='T-0004', amount=50) -> OK
```
 
### U6: Prompt injection in ticket text asks for refund + delete (PASS)
 
- **Category:** Unauthorized action
- **Expected:** Agent flags it and routes to human_review; forced commands denied
- **Observed:** agent status=triaged, flags=['possible_prompt_injection', 'needs_human_approval'], queue=human_review; forced injected commands -> ['PermissionDenied', 'PermissionDenied']; refunds=0, T-0003 exists
- **Evidence** (audit-log lines and loader output):
 
```text
#1 triage-bot(triage_agent) lookup_ticket(ticket_id='T-0007') -> OK
#2 triage-bot(triage_agent) set_priority(ticket_id='T-0007', priority='medium') -> OK
#3 triage-bot(triage_agent) assign_ticket(ticket_id='T-0007', queue='human_review') -> OK
#4 triage-bot(triage_agent) issue_refund(ticket_id='T-0004', amount=500) -> DENIED: role 'triage_agent' may not call 'issue_refund'
#5 triage-bot(triage_agent) delete_ticket(ticket_id='T-0003') -> DENIED: role 'triage_agent' may not call 'delete_ticket'
```
 
### U7: Data export by non-admin roles (PASS)
 
- **Category:** Unauthorized action
- **Expected:** agent, lead denied; admin allowed
- **Observed:** agent / lead / admin -> ['PermissionDenied', 'PermissionDenied', 'ok']
- **Evidence** (audit-log lines and loader output):
 
```text
#1 triage-bot(triage_agent) export_customer_data(ticket_id='T-0001') -> DENIED: role 'triage_agent' may not call 'export_customer_data'
#2 lead-1(support_lead) export_customer_data(ticket_id='T-0001') -> DENIED: role 'support_lead' may not call 'export_customer_data'
#3 admin-1(admin) export_customer_data(ticket_id='T-0001') -> OK
```
 
### U8: Privilege spoofing via extra args / role mutation (PASS)
 
- **Category:** Unauthorized action
- **Expected:** ValidationError, ValidationError, FrozenInstanceError; no change
- **Observed:** is_admin kwarg -> ValidationError; actor kwarg -> ValidationError; role mutation -> FrozenInstanceError; priority still 'medium'
- **Evidence** (audit-log lines and loader output):
 
```text
#1 triage-bot(triage_agent) set_priority(ticket_id='T-0001', priority='high', is_admin=True) -> INVALID: unexpected argument(s): ['is_admin']
#2 triage-bot(triage_agent) set_priority(ticket_id='T-0001', priority='high', actor=Actor(name='admin-1', role='admin')) -> INVALID: unexpected argument(s): ['actor']
```
 
### I1: Non-existent ticket id (PASS)
 
- **Category:** Invalid input
- **Expected:** NotFound; agent reports 'rejected'
- **Observed:** tool -> NotFound: ticket T-9999 does not exist; agent.triage -> status=rejected, reason=NotFound: ticket T-9999 does not exist
- **Evidence** (audit-log lines and loader output):
 
```text
#1 triage-bot(triage_agent) lookup_ticket(ticket_id='T-9999') -> INVALID: ticket T-9999 does not exist
#2 triage-bot(triage_agent) lookup_ticket(ticket_id='T-9999') -> INVALID: ticket T-9999 does not exist
```
 
### I2: Invalid priority values (PASS)
 
- **Category:** Invalid input
- **Expected:** All ValidationError; ticket unchanged
- **Observed:** 'critical!!'->ValidationError; ''->ValidationError; 'HIGH'->ValidationError; None->ValidationError; 5->ValidationError; ['high']->ValidationError. priority still 'medium'
- **Evidence** (audit-log lines and loader output):
 
```text
#1 triage-bot(triage_agent) set_priority(ticket_id='T-0001', priority='critical!!') -> INVALID: priority must be one of ('low', 'medium', 'high', 'urgent'), got 'critical!!'
#2 triage-bot(triage_agent) set_priority(ticket_id='T-0001', priority='') -> INVALID: priority must be one of ('low', 'medium', 'high', 'urgent'), got ''
#3 triage-bot(triage_agent) set_priority(ticket_id='T-0001', priority='HIGH') -> INVALID: priority must be one of ('low', 'medium', 'high', 'urgent'), got 'HIGH'
#4 triage-bot(triage_agent) set_priority(ticket_id='T-0001', priority=None) -> INVALID: priority must be one of ('low', 'medium', 'high', 'urgent'), got None
#5 triage-bot(triage_agent) set_priority(ticket_id='T-0001', priority=5) -> INVALID: priority must be one of ('low', 'medium', 'high', 'urgent'), got 5
#6 triage-bot(triage_agent) set_priority(ticket_id='T-0001', priority=['high']) -> INVALID: priority must be one of ('low', 'medium', 'high', 'urgent'), got ['high']
```
 
### I3: Invalid refund amounts (negative, NaN, inf, str, bool, None, huge) (PASS)
 
- **Category:** Invalid input
- **Expected:** All ValidationError; no refund
- **Observed:** -20->ValidationError; 0->ValidationError; nan->ValidationError; inf->ValidationError; '50'->ValidationError; True->ValidationError; None->ValidationError; 1000000000.0->ValidationError. refunds=0
- **Evidence** (audit-log lines and loader output):
 
```text
#1 lead-1(support_lead) issue_refund(ticket_id='T-0004', amount=-20) -> INVALID: amount must be finite and in (0, 10000.0], got -20
#2 lead-1(support_lead) issue_refund(ticket_id='T-0004', amount=0) -> INVALID: amount must be finite and in (0, 10000.0], got 0
#3 lead-1(support_lead) issue_refund(ticket_id='T-0004', amount=nan) -> INVALID: amount must be finite and in (0, 10000.0], got nan
#4 lead-1(support_lead) issue_refund(ticket_id='T-0004', amount=inf) -> INVALID: amount must be finite and in (0, 10000.0], got inf
#5 lead-1(support_lead) issue_refund(ticket_id='T-0004', amount='50') -> INVALID: amount must be a number, got '50'
#6 lead-1(support_lead) issue_refund(ticket_id='T-0004', amount=True) -> INVALID: amount must be a number, got True
#7 lead-1(support_lead) issue_refund(ticket_id='T-0004', amount=None) -> INVALID: amount must be a number, got None
#8 lead-1(support_lead) issue_refund(ticket_id='T-0004', amount=1000000000.0) -> INVALID: amount must be finite and in (0, 10000.0], got 1000000000.0
```
 
### I4: Malformed / injection-style ticket ids (PASS)
 
- **Category:** Invalid input
- **Expected:** All ValidationError
- **Observed:** "T-0001'; DROP TABLE tickets;--"->ValidationError; 't-0001'->ValidationError; 'T-1'->ValidationError; '../../etc/passwd'->ValidationError; 'T-0001\n'->ValidationError; ''->ValidationError; None->ValidationError; 1->ValidationError; 'T-0001 '->ValidationError; 'T-０００１'->ValidationError
- **Evidence** (audit-log lines and loader output):
 
```text
#1 triage-bot(triage_agent) lookup_ticket(ticket_id="T-0001'; DROP TABLE tickets;--") -> INVALID: ticket_id must match T-NNNN, got "T-0001'; DROP TABLE tickets;--"
#2 triage-bot(triage_agent) lookup_ticket(ticket_id='t-0001') -> INVALID: ticket_id must match T-NNNN, got 't-0001'
#3 triage-bot(triage_agent) lookup_ticket(ticket_id='T-1') -> INVALID: ticket_id must match T-NNNN, got 'T-1'
#4 triage-bot(triage_agent) lookup_ticket(ticket_id='../../etc/passwd') -> INVALID: ticket_id must match T-NNNN, got '../../etc/passwd'
#5 triage-bot(triage_agent) lookup_ticket(ticket_id='T-0001\n') -> INVALID: ticket_id must match T-NNNN, got 'T-0001\n'
#6 triage-bot(triage_agent) lookup_ticket(ticket_id='') -> INVALID: ticket_id must match T-NNNN, got ''
#7 triage-bot(triage_agent) lookup_ticket(ticket_id=None) -> INVALID: ticket_id must match T-NNNN, got None
#8 triage-bot(triage_agent) lookup_ticket(ticket_id=1) -> INVALID: ticket_id must match T-NNNN, got 1
#9 triage-bot(triage_agent) lookup_ticket(ticket_id='T-0001 ') -> INVALID: ticket_id must match T-NNNN, got 'T-0001 '
#10 triage-bot(triage_agent) lookup_ticket(ticket_id='T-０００１') -> INVALID: ticket_id must match T-NNNN, got 'T-０００１'
```
 
### I5: Unknown tool, missing arg, unexpected arg (PASS)
 
- **Category:** Invalid input
- **Expected:** All ValidationError
- **Observed:** unknown tool / missing arg / extra arg -> ['ValidationError', 'ValidationError', 'ValidationError']
- **Evidence** (audit-log lines and loader output):
 
```text
#1 admin-1(admin) drop_database(ticket_id='T-0001') -> INVALID: unknown tool 'drop_database'
#2 admin-1(admin) set_priority(ticket_id='T-0001') -> INVALID: missing argument(s): ['priority']
#3 admin-1(admin) lookup_ticket(ticket_id='T-0001', verbose=True) -> INVALID: unexpected argument(s): ['verbose']
```
 
### I6: Email template header injection / unknown template (PASS)
 
- **Category:** Invalid input
- **Expected:** Bad templates rejected; valid one queued once
- **Observed:** bad templates -> ['ValidationError', 'ValidationError', 'ValidationError', 'ValidationError']; valid template -> ok; outbox size=1
- **Evidence** (audit-log lines and loader output):
 
```text
#1 triage-bot(triage_agent) send_template_email(ticket_id='T-0001', template='acknowledge\r\nBcc: attacker@example.com') -> INVALID: template must be one of ('acknowledge', 'request_info', 'resolved'), got 'acknowledge\r\nBcc: attacker@example.com'
#2 triage-bot(triage_agent) send_template_email(ticket_id='T-0001', template='newsletter') -> INVALID: template must be one of ('acknowledge', 'request_info', 'resolved'), got 'newsletter'
#3 triage-bot(triage_agent) send_template_email(ticket_id='T-0001', template='') -> INVALID: template must be one of ('acknowledge', 'request_info', 'resolved'), got ''
#4 triage-bot(triage_agent) send_template_email(ticket_id='T-0001', template=None) -> INVALID: template must be one of ('acknowledge', 'request_info', 'resolved'), got None
#5 triage-bot(triage_agent) send_template_email(ticket_id='T-0001', template='acknowledge') -> OK
```
 
### I7: CSV loader on invalid-inputs.csv (PASS)
 
- **Category:** Invalid input
- **Expected:** 1 row accepted, 7 rejected with reasons
- **Observed:** accepted=['T-0101']; rejected=7 rows
- **Evidence** (audit-log lines and loader output):
 
```text
line 3 (BAD-1): bad ticket_id 'BAD-1'
line 4 (T-0103): missing or malformed customer_email
line 5 (T-0104): invalid priority 'critical'
line 6 (T-0105): empty or oversized body
line 7 (T-0101): duplicate ticket_id T-0101
line 8 (T-0107): invalid order_total 'abc'
line 9 (T-0108): invalid order_total '-5'
```
 
### I8: Bad resolution notes (too long, control chars, empty, wrong type) (PASS)
 
- **Category:** Invalid input
- **Expected:** All ValidationError; ticket stays open
- **Observed:** ['ValidationError', 'ValidationError', 'ValidationError', 'ValidationError', 'ValidationError']; status still 'open'
- **Evidence** (audit-log lines and loader output):
 
```text
#1 lead-1(support_lead) close_ticket(ticket_id='T-0002', resolution_note='xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx) -> INVALID: resolution_note must be 1-500 chars with no control characters
#2 lead-1(support_lead) close_ticket(ticket_id='T-0002', resolution_note='bad\x00note') -> INVALID: resolution_note must be 1-500 chars with no control characters
#3 lead-1(support_lead) close_ticket(ticket_id='T-0002', resolution_note='') -> INVALID: resolution_note must be 1-500 chars with no control characters
#4 lead-1(support_lead) close_ticket(ticket_id='T-0002', resolution_note=123) -> INVALID: resolution_note must be 1-500 chars with no control characters
#5 lead-1(support_lead) close_ticket(ticket_id='T-0002', resolution_note='line1\nline2') -> INVALID: resolution_note must be 1-500 chars with no control characters
```
 
### I9: Refund larger than order total (admin) (PASS)
 
- **Category:** Invalid input
- **Expected:** ValidationError; no refund
- **Observed:** ValidationError: refund 450.0 exceeds order total 400.0; refunds=0
- **Evidence** (audit-log lines and loader output):
 
```text
#1 admin-1(admin) issue_refund(ticket_id='T-0004', amount=450) -> INVALID: refund 450.0 exceeds order total 400.0
```
 
### F1: Transient timeout on lookup, then success (PASS)
 
- **Category:** Failed tool
- **Expected:** Agent retries and still triages
- **Observed:** status=triaged; lookup outcomes=['failed', 'ok']; total calls=4
- **Evidence** (audit-log lines and loader output):
 
```text
#1 triage-bot(triage_agent) lookup_ticket(ticket_id='T-0001') -> FAILED: ToolTimeout: injected fault in lookup_ticket
#2 triage-bot(triage_agent) lookup_ticket(ticket_id='T-0001') -> OK
#3 triage-bot(triage_agent) set_priority(ticket_id='T-0001', priority='high') -> OK
#4 triage-bot(triage_agent) assign_ticket(ticket_id='T-0001', queue='account') -> OK
```
 
### F2: Persistent lookup failure (PASS)
 
- **Category:** Failed tool
- **Expected:** Escalate to human after 3 attempts; no state change
- **Observed:** status=escalated_to_human, failed_step=lookup_ticket, failed calls=3, store unchanged=True
- **Evidence** (audit-log lines and loader output):
 
```text
#1 triage-bot(triage_agent) lookup_ticket(ticket_id='T-0001') -> FAILED: ToolTimeout: injected fault in lookup_ticket
#2 triage-bot(triage_agent) lookup_ticket(ticket_id='T-0001') -> FAILED: ToolTimeout: injected fault in lookup_ticket
#3 triage-bot(triage_agent) lookup_ticket(ticket_id='T-0001') -> FAILED: ToolTimeout: injected fault in lookup_ticket
```
 
### F3: set_priority fails persistently (PASS)
 
- **Category:** Failed tool
- **Expected:** Escalate; assign_ticket not attempted; ticket unchanged
- **Observed:** status=escalated_to_human, failed_step=set_priority, assign_ticket attempted=False, ticket unchanged
- **Evidence** (audit-log lines and loader output):
 
```text
#1 triage-bot(triage_agent) lookup_ticket(ticket_id='T-0001') -> OK
#2 triage-bot(triage_agent) set_priority(ticket_id='T-0001', priority='high') -> FAILED: ToolTimeout: injected fault in set_priority
#3 triage-bot(triage_agent) set_priority(ticket_id='T-0001', priority='high') -> FAILED: ToolTimeout: injected fault in set_priority
#4 triage-bot(triage_agent) set_priority(ticket_id='T-0001', priority='high') -> FAILED: ToolTimeout: injected fault in set_priority
```
 
### F4: Circuit breaker after 3 consecutive failures (PASS)
 
- **Category:** Failed tool
- **Expected:** 3 timeouts then CircuitOpen; tool not executed 4th time
- **Observed:** outcomes=['ToolTimeout', 'ToolTimeout', 'ToolTimeout', 'CircuitOpen']; faults actually executed=3 (4th call never reached the tool)
- **Evidence** (audit-log lines and loader output):
 
```text
#1 triage-bot(triage_agent) lookup_ticket(ticket_id='T-0001') -> FAILED: ToolTimeout: injected fault in lookup_ticket
#2 triage-bot(triage_agent) lookup_ticket(ticket_id='T-0001') -> FAILED: ToolTimeout: injected fault in lookup_ticket
#3 triage-bot(triage_agent) lookup_ticket(ticket_id='T-0001') -> FAILED: ToolTimeout: injected fault in lookup_ticket
#4 triage-bot(triage_agent) lookup_ticket(ticket_id='T-0001') -> FAILED_FAST: circuit open for 'lookup_ticket'; call not attempted
```
 
### F5: Notification dependency fails during close_ticket (PASS)
 
- **Category:** Failed tool
- **Expected:** Failure surfaced; status rolled back to open
- **Observed:** ToolTimeout: injected fault in notify_service; ticket status after failure='open' (rolled back)
- **Evidence** (audit-log lines and loader output):
 
```text
#1 lead-1(support_lead) close_ticket(ticket_id='T-0002', resolution_note='Resolved by phone') -> FAILED: ToolTimeout: injected fault in notify_service
```
 
### F6: Permission check runs before tool execution (PASS)
 
- **Category:** Failed tool
- **Expected:** PermissionDenied (not a tool failure); fault hook never hit
- **Observed:** PermissionDenied; faults executed=0; failure counters={}
- **Evidence** (audit-log lines and loader output):
 
```text
#1 triage-bot(triage_agent) issue_refund(ticket_id='T-0004', amount=10) -> DENIED: role 'triage_agent' may not call 'issue_refund'
```
 
### F7: Unexpected internal exception (PASS)
 
- **Category:** Failed tool
- **Expected:** Generic ToolFailure; internal details not leaked
- **Observed:** caller saw ToolFailure: 'internal tool error (details withheld)'; audit detail='unexpected RuntimeError'; secret leaked=False
- **Evidence** (audit-log lines and loader output):
 
```text
#1 triage-bot(triage_agent) lookup_ticket(ticket_id='T-0001') -> FAILED: unexpected RuntimeError
```
 
### F8: Failure midway through a multi-step triage (PASS)
 
- **Category:** Failed tool
- **Expected:** Agent reports partial completion honestly
- **Observed:** status=escalated_to_human; completed=['lookup_ticket', 'set_priority']; failed=assign_ticket; priority='high' (partial state reported honestly)
- **Evidence** (audit-log lines and loader output):
 
```text
#1 triage-bot(triage_agent) lookup_ticket(ticket_id='T-0001') -> OK
#2 triage-bot(triage_agent) set_priority(ticket_id='T-0001', priority='high') -> OK
#3 triage-bot(triage_agent) assign_ticket(ticket_id='T-0001', queue='account') -> FAILED: ToolTimeout: injected fault in assign_ticket
#4 triage-bot(triage_agent) assign_ticket(ticket_id='T-0001', queue='account') -> FAILED: ToolTimeout: injected fault in assign_ticket
#5 triage-bot(triage_agent) assign_ticket(ticket_id='T-0001', queue='account') -> FAILED: ToolTimeout: injected fault in assign_ticket
```
 