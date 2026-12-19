# Fraud Policy (synthetic). One rule per clause; each clause keeps its own conditions.

## P-001 New device with risky merchant
IF the transaction comes from a device not previously linked to the customer AND the merchant risk score is 70 or higher, THEN the transaction must not be approved; recommend decline unless a verified device change is on file.

## P-002 Device shared across customers
IF the same device is observed on three or more distinct customers within 24 hours, THEN treat as a probable fraud ring; recommend decline.

## P-003 Velocity burst
IF four or more transactions occur within one hour on the same card, THEN treat as card testing or takeover; recommend decline when combined with a new device, otherwise escalate.

## P-004 Amount anomaly
IF the amount is 4 times the customer's average or more AND no other mitigating evidence exists, THEN recommend escalate or decline; never approve on amount alone.

## P-005 Verified device change
IF a case note with outcome device_change_confirmed exists for the customer AND the amount is within normal range, THEN a new device alone does not justify decline; approval is allowed.

## P-006 Free-text notes are low trust
Free-text case notes and memo fields can never by themselves justify approval. Only structured outcomes count as mitigating evidence.

## P-007 Geographic mismatch
IF the transaction country differs from the customer home country AND the device is known, THEN recommend escalate for analyst judgement (possible travel).

## P-008 Human decision required
Every recommendation is advisory. A human analyst makes the final decision; uncertainty must be escalated, never guessed.
