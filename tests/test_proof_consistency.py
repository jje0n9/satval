from risk_assessment.models import Node
from risk_assessment.proof import enumerate_proof_scenarios


def test_shared_or_prerequisite_keeps_one_consistent_alternative():
    # Both branches of rule 2 need state 5, which can use rule 6 or rule 7.
    types={1:'OR',2:'AND',3:'AND',4:'AND',5:'OR',6:'AND',7:'AND',8:'LEAF',9:'LEAF'}
    nodes={n:Node(str(n),kind,kind=='LEAF') for n,kind in types.items()}
    children={1:[2],2:[3,4],3:[5],4:[5],5:[6,7],6:[8],7:[9]}
    proofs=enumerate_proof_scenarios(1,nodes,children,100,100)
    assert {tuple(p) for p in proofs}=={(1,2,3,4,5,6,8),(1,2,3,4,5,7,9)}


def test_independent_or_choices_are_not_discarded():
    types={1:'AND',2:'OR',3:'OR',4:'LEAF',5:'LEAF',6:'LEAF',7:'LEAF'}
    nodes={n:Node(str(n),kind,kind=='LEAF') for n,kind in types.items()}
    proofs=enumerate_proof_scenarios(1,nodes,{1:[2,3],2:[4,5],3:[6,7]},100,100)
    assert len(proofs)==4
    assert all(len(set(p)&{4,5})==len(set(p)&{6,7})==1 for p in proofs)
