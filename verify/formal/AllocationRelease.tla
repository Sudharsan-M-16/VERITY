--------------------------- MODULE AllocationRelease ---------------------------
EXTENDS Naturals
CONSTANT RetainActiveClaim
VARIABLES generation, pinned, released, owners, approval
vars == <<generation,pinned,released,owners,approval>>
Init == /\ generation = 1 /\ pinned = 0 /\ released = FALSE
        /\ owners = {"manual"} /\ approval = {"manual"}

Propose == /\ ~released /\ pinned # generation
           /\ pinned' = generation /\ UNCHANGED <<generation,released,owners,approval>>
Late == /\ generation = 1 /\ generation' = 2
        /\ UNCHANGED <<pinned,released,owners,approval>>
Release == /\ ~released /\ pinned = generation
           /\ released' = TRUE
           /\ owners' = IF RetainActiveClaim THEN owners ELSE {}
           /\ UNCHANGED <<generation,pinned,approval>>
Automatic == /\ released /\ owners' = owners \union {"automatic"}
             /\ UNCHANGED <<generation,pinned,released,approval>>
Next == Propose \/ Late \/ Release \/ Automatic
Spec == Init /\ [][Next]_vars
Exclusive == \A a,b \in owners : a = b
HistoricalApproval == approval = {"manual"}
CurrentAtRelease == [] [released' /\ ~released => pinned = generation]_vars
=============================================================================
