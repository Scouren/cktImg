* common-mode feedback: R||C averaging, two PMOS pairs under their tails comparing cm with a
* reference, diode loads, and a current subtraction into the output diode
*@ net vb1 vb2 vref : bias
*@ net cm s1 s2 : signal
*@ stage pairs : mta mtb ma1 ma2 mb1 mb2
*@ match mta mtb
*@ match ma1 ma2
*@ match mb2 mb1
*@ stage out : mn2 mp1 mp2 mn4 mnf mpc
*@ flow outn -> rb -> pairs -> out -> vc
*@ flow outp -> ra -> pairs
.model nch nmos
.model pch pmos
.subckt cmfb outp outn vc vref vb2 vb1 vdd vss
RA outp cm 500k
CA outp cm 20f
RB outn cm 500k
CB outn cm 20f
MTA ta vb2 vdd vdd pch
MTB tb vb2 vdd vdd pch
MA1 s1 cm ta vdd pch
MA2 s2 vref ta vdd pch
MB2 s2 vref tb vdd pch
MB1 s1 cm tb vdd pch
MN1 s1 s1 vss vss nch
MN3 s2 s2 vss vss nch
MN2 p1 s1 vss vss nch
MP1 p1 p1 vdd vdd pch
MP2 vc p1 vdd vdd pch
MN4 vc s2 vss vss nch
MNF vc vb1 vss vss nch
MPC vc vc vdd vdd pch
.ends
