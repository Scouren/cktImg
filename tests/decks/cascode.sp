* folded cascode amplifier
*@ column m3 m5 m7 m9
*@ column m4 m6 m8 m10
*@ row m3 m4
*@ row m5 m6
*@ row m7 m8
*@ row m9 m10
*@ face m3 m5 m7 m9 : g right
*@ face m4 m6 m8 m10 : g left
*@ wire vbp level : m3.g m4.g
*@ wire vbcp level : m5.g m6.g
*@ wire vbcn level : m7.g m8.g
*@ wire x level : m9.g x.up m10.g
*@ wire x.up upright : x.top x
*@ wire x.top level : m5.d x.up
*@ row m1 m2
*@ left m2 m3 m4
*@ match m1/m2 m0
*@ above m1 m0
*@ face m1 m0 : g left
*@ face m2 : g right
*@ wire tail level : m1.s m0.d m2.s
*@ wire fa level : m1.d m5.s
*@ wire fb level : m2.d m6.s
*@ wire inp level : @inp m1.g
*@ name inn : m2.g
*@ column @inp @inn @vbn @vbcn @vbp @vbcp @vdd @vss
*@ wire out level : m6.d cl.1 @out
*@ left m4 cl @out
*@ face cl : 1 up
*@ sign vdd : m3.s m4.s
*@ sign vss : m0.s m9.s m10.s cl.2
*@ name vbn : m0.g
*@ name vbp : vbp
*@ name vbcp : vbcp
*@ name vbcn : vbcn
*@ note : Folded cascode amplifier
*@ note over m1 m2 m0 : Input pair
*@ note over m3 m5 m7 m9 m4 m6 m8 m10 : Cascodes
*@ note cl : load
.model nch nmos
.model pch pmos
.subckt ota inp inn out vbn vbcn vbp vbcp vdd vss
M0 tail vbn vss vss nch W=8u L=0.5u
M1 fa inp tail vss nch W=10u L=0.3u
M2 fb inn tail vss nch W=10u L=0.3u
M3 fa vbp vdd vdd pch W=16u L=0.5u
M4 fb vbp vdd vdd pch W=16u L=0.5u
M5 x vbcp fa vdd pch W=8u L=0.3u
M6 out vbcp fb vdd pch W=8u L=0.3u
M7 x vbcn ca vss nch W=4u L=0.3u
M8 out vbcn cb vss nch W=4u L=0.3u
M9 ca x vss vss nch W=6u L=0.5u
M10 cb x vss vss nch W=6u L=0.5u
CL out vss 1p
.ends
