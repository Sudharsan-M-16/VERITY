------------------------- MODULE ShortfallPosting -------------------------
EXTENDS Naturals
CONSTANT SkipJournal
Ids == {"one", "two"}
VARIABLES head, pinned, approved, journal
vars == <<head, pinned, approved, journal>>

Init == /\ head = 1
        /\ pinned = [id \in Ids |-> 0]
        /\ approved = {}
        /\ journal = {}

Propose(id) == /\ pinned[id] = 0
               /\ pinned' = [pinned EXCEPT ![id] = head]
               /\ UNCHANGED <<head, approved, journal>>

NewEvidence == /\ head = 1
               /\ head' = 2
               /\ UNCHANGED <<pinned, approved, journal>>

Commit(id) == /\ approved = {}
              /\ pinned[id] = head
              /\ approved' = {id}
              /\ journal' = IF SkipJournal THEN {} ELSE {id}
              /\ UNCHANGED <<head, pinned>>

Next == NewEvidence \/ \E id \in Ids : Propose(id) \/ Commit(id)
Spec == Init /\ [][Next]_vars

AtomicEffect == approved = journal
OneWriteOff == \A i,j \in journal : i = j
StableEffect == [] [journal \subseteq journal']_vars
=============================================================================
