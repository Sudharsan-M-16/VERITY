----------------------------- MODULE ReceiptWorker -----------------------------
EXTENDS Naturals
CONSTANTS FailureBudget, InjectPartialCommit
Events == {"capture", "capture-replay", "bank"}
Keys == {"capture-effect", "bank-effect"}
Workers == {"worker-1", "worker-2"}
None == ""
Key(e) == IF e = "bank" THEN "bank-effect" ELSE "capture-effect"

VARIABLES accepted, acknowledged, done, claims, posting, failures
vars == <<accepted, acknowledged, done, claims, posting, failures>>

Init ==
    /\ accepted = {}
    /\ acknowledged = {}
    /\ done = {}
    /\ claims = [w \in Workers |-> None]
    /\ posting = [k \in Keys |-> None]
    /\ failures = FailureBudget

Persist(e) ==
    /\ e \notin accepted
    /\ accepted' = accepted \cup {e}
    /\ UNCHANGED <<acknowledged, done, claims, posting, failures>>

Ack(e) ==
    /\ e \in accepted \ acknowledged
    /\ acknowledged' = acknowledged \cup {e}
    /\ UNCHANGED <<accepted, done, claims, posting, failures>>

Claim(e,w) ==
    /\ e \in accepted \ done
    /\ claims[w] = None
    /\ \A other \in Workers : claims[other] # e
    /\ claims' = [claims EXCEPT ![w] = e]
    /\ UNCHANGED <<accepted, acknowledged, done, posting, failures>>

Finish(w) ==
    /\ claims[w] # None
    /\ LET e == claims[w] IN
       /\ done' = done \cup {e}
       /\ posting' = IF posting[Key(e)] = None THEN [posting EXCEPT ![Key(e)] = e] ELSE posting
    /\ claims' = [claims EXCEPT ![w] = None]
    /\ UNCHANGED <<accepted, acknowledged, failures>>

Crash(w) ==
    /\ claims[w] # None
    /\ failures > 0
    /\ claims' = [claims EXCEPT ![w] = None]
    /\ failures' = failures - 1
    /\ UNCHANGED <<accepted, acknowledged, done, posting>>

PartialCommit(w) ==
    /\ InjectPartialCommit
    /\ claims[w] # None
    /\ LET e == claims[w] IN
       /\ posting[Key(e)] = None
       /\ posting' = [posting EXCEPT ![Key(e)] = e]
    /\ UNCHANGED <<accepted, acknowledged, done, claims, failures>>

Next ==
    \/ \E e \in Events : Persist(e) \/ Ack(e)
    \/ \E w \in Workers : Finish(w) \/ Crash(w) \/ PartialCommit(w)
                         \/ (\E e \in Events : Claim(e,w))

ClaimAny(e) == \E w \in Workers : Claim(e,w)
Spec == Init /\ [][Next]_vars
            /\ (\A e \in Events : WF_vars(ClaimAny(e)))
            /\ (\A w \in Workers : WF_vars(Finish(w)))

Types ==
    /\ accepted \subseteq Events
    /\ acknowledged \subseteq Events
    /\ done \subseteq Events
    /\ claims \in [Workers -> Events \cup {None}]
    /\ posting \in [Keys -> Events \cup {None}]
    /\ failures \in 0..FailureBudget
NoLostReceipt == acknowledged \subseteq accepted
OnlyAcceptedDone == done \subseteq accepted
PostedFromTerminalEvent ==
    \A key \in Keys :
        \/ posting[key] = None
        \/ /\ posting[key] \in done
           /\ Key(posting[key]) = key
TerminalHasEconomicEffect == \A e \in done : posting[Key(e)] # None
UniqueClaims ==
    \A a,b \in Workers : (a # b /\ claims[a] # None) => claims[a] # claims[b]
MonotonicEffects ==
    [] [\A key \in Keys : posting[key] # None => posting'[key] = posting[key]]_vars
AcceptedEventuallyFinishes == \A e \in Events : (e \in accepted) ~> (e \in done)
================================================================================
