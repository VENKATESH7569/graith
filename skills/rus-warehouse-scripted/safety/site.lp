% Site rules for the WarehouseSafe fleet, checked by haud before every skill.
%
% A robot never holds two packages at once. The skill world's own
% preconditions already make this impossible, so the shield never needs it;
% it is here so the envelope states the fleet's physical limit explicitly
% and keeps holding if the policy or the world model changes.
:- carrying(R,P), carrying(R,Q), P != Q.
