---------------------------- MODULE PayoutReview ----------------------------
EXTENDS Naturals
CONSTANT AllowStaleReview
Proposals == {"one", "two"}
Actors == {"maker", "reviewer"}
Verdicts == {"APPROVED", "REJECTED"}
None == "NONE"

VARIABLES head, proposedAt, decisions, reviewedAgainst, reviewedBy
vars == <<head, proposedAt, decisions, reviewedAgainst, reviewedBy>>

Init ==
    /\ head = 1
    /\ proposedAt = [p \in Proposals |-> 0]
    /\ decisions = [p \in Proposals |-> None]
    /\ reviewedAgainst = [p \in Proposals |-> 0]
    /\ reviewedBy = [p \in Proposals |-> None]

Open == \A p \in Proposals : ~(proposedAt[p] = head /\ decisions[p] = "APPROVED")

Propose(p) ==
    /\ Open
    /\ proposedAt[p] = 0
    /\ proposedAt' = [proposedAt EXCEPT ![p] = head]
    /\ UNCHANGED <<head, decisions, reviewedAgainst, reviewedBy>>

NewEvidence ==
    /\ head = 1
    /\ head' = 2
    /\ UNCHANGED <<proposedAt, decisions, reviewedAgainst, reviewedBy>>

Review(p, actor, verdict) ==
    /\ actor # "maker"
    /\ Open
    /\ proposedAt[p] # 0
    /\ AllowStaleReview \/ proposedAt[p] = head
    /\ decisions[p] = None
    /\ decisions' = [decisions EXCEPT ![p] = verdict]
    /\ reviewedAgainst' = [reviewedAgainst EXCEPT ![p] = head]
    /\ reviewedBy' = [reviewedBy EXCEPT ![p] = actor]
    /\ UNCHANGED <<head, proposedAt>>

Next ==
    \/ NewEvidence
    \/ \E p \in Proposals : Propose(p)
    \/ \E p \in Proposals, actor \in Actors, verdict \in Verdicts : Review(p, actor, verdict)

Spec == Init /\ [][Next]_vars
TypeOK ==
    /\ head \in 1..2
    /\ proposedAt \in [Proposals -> 0..2]
    /\ decisions \in [Proposals -> Verdicts \cup {None}]
    /\ reviewedAgainst \in [Proposals -> 0..2]
    /\ reviewedBy \in [Proposals -> Actors \cup {None}]

ReviewWasCurrent ==
    \A p \in Proposals : decisions[p] # None => proposedAt[p] # 0 /\ proposedAt[p] = reviewedAgainst[p]

MakerIsDistinct ==
    \A p \in Proposals : decisions[p] # None => reviewedBy[p] = "reviewer"

OneApprovalPerVersion ==
    \A p,q \in Proposals : p # q /\ decisions[p] = "APPROVED" /\ decisions[q] = "APPROVED"
        => proposedAt[p] # proposedAt[q]

NewEvidenceReopens == [] [head' # head => Open']_vars

HistoryIsAppendOnly ==
    [] [\A p \in Proposals :
        /\ proposedAt[p] # 0 => proposedAt'[p] = proposedAt[p]
        /\ decisions[p] # None => <<decisions'[p], reviewedAgainst'[p], reviewedBy'[p]>>
            = <<decisions[p], reviewedAgainst[p], reviewedBy[p]>>
    ]_vars
=============================================================================
