---------------------------- MODULE MovementOwnership ----------------------------
EXTENDS Naturals
CONSTANT SkipExclusiveGuard

Recommendations == {"one", "two"}
VARIABLES generation, pinned, approved, owners
vars == <<generation, pinned, approved, owners>>

Init == /\ generation = 1
        /\ pinned = [id \in Recommendations |-> 0]
        /\ approved = {}
        /\ owners = {}

Propose(id) == /\ pinned[id] = 0
               /\ pinned' = [pinned EXCEPT ![id] = generation]
               /\ UNCHANGED <<generation, approved, owners>>

Advance == /\ generation < 3
           /\ generation' = generation + 1
           /\ owners' = owners \ {"auto"}
           /\ UNCHANGED <<pinned, approved>>

Auto == /\ approved = {}
        /\ owners' = {"auto"}
        /\ UNCHANGED <<generation, pinned, approved>>

Approve(id) == /\ approved = {}
               /\ pinned[id] = generation
               /\ (SkipExclusiveGuard \/ owners = {})
               /\ approved' = {id}
               /\ owners' = owners \union {id}
               /\ UNCHANGED <<generation, pinned>>

Next == Advance \/ Auto \/ \E id \in Recommendations : Propose(id) \/ Approve(id)
Spec == Init /\ [][Next]_vars

Exclusive == \A a,b \in owners : a = b
ApprovalOwns == approved = owners \ {"auto"}
StableApproval == [] [approved \subseteq approved']_vars
CurrentOnApproval == [] [\A id \in approved' \ approved : pinned[id] = generation]_vars
=================================================================================
