------------------------- MODULE CompensatingReversal -------------------------
EXTENDS Naturals
CONSTANT OmitCredit
Ids == {"one", "two"}
VARIABLES approvals, journal, original, debit, credit
vars == <<approvals,journal,original,debit,credit>>
Init == /\ approvals = {} /\ journal = {} /\ original = TRUE
        /\ debit = 0 /\ credit = 0
Commit(id) == /\ approvals = {}
              /\ approvals' = {id} /\ journal' = {id}
              /\ debit' = 10 /\ credit' = IF OmitCredit THEN 0 ELSE 10
              /\ UNCHANGED original
Next == \E id \in Ids : Commit(id)
Spec == Init /\ [][Next]_vars
Balanced == debit = credit
AtomicLinkedEffect == /\ original /\ approvals = journal
                      /\ \A a,b \in journal : a = b
                      /\ (journal # {} => debit = 10)
=============================================================================
