* current-starved ring oscillator, three stages and a buffer
*@ column mpc1 mp1 mn1 mnc1
*@ column mpc2 mp2 mn2 mnc2
*@ column mpc3 mp3 mn3 mnc3
*@ row mpc[1..3]
*@ row mp[1..3]
*@ row mn[1..3]
*@ row mnc[1..3]
*@ face mpc[1..3] mp[1..3] mn[1..3] mnc[1..3] : g left
*@ column mb2 mb1
*@ row mb2 mpc1
*@ row mb1 mnc1
*@ face mb1 : g left
*@ face mb2 : g right
*@ wire vctl level : @vctl mb1.g
*@ name vctl : mnc[1..3].g
*@ wire pb level : pb.d pb.b pb.a[1..3]
*@ wire pb.d upright : mb2.d pb mb1.d
*@ wire pb.b upright : mb2.g pb
*@ wire pb.a1 upright : mpc1.g pb
*@ wire pb.a2 upright : mpc2.g pb
*@ wire pb.a3 upright : mpc3.g pb
*@ above mpc1 pb mp1
*@ left mb2 pb.b n3.in pb.a1 mpc1 pb.a2 mpc2 pb.a3 mpc3
*@ wire n1 level : mp1.d n1.in
*@ wire n1.in upright : mp2.g n1 mn2.g
*@ wire n2 level : mp2.d n2.in
*@ wire n2.in upright : mp3.g n2 mn3.g
*@ wire n3 level : mp3.d n3.up
*@ wire n3.up upright : n3.fb n3 mp4.g mn4.g
*@ wire n3.fb level : n3.in n3.up
*@ wire n3.in upright : n3.fb mp1.g mn1.g
*@ above n3.fb mpc1
*@ left mb1 n3.in mp1 n1.in mp2 n2.in mp3 n3.up mp4 @osc
*@ column mp4 mn4
*@ face mp4 mn4 : g left
*@ wire osc level : mp4.d @osc
*@ sign vdd : mb2.s mpc[1..3].s mp4.s
*@ sign vss : mb1.s mnc[1..3].s mn4.s
*@ left @vdd mb1
*@ column @vdd @vss
*@ above mnc1 @vdd
*@ hide mp[1..3].text
*@ note over mb1 mb2 : Bias
*@ note over mpc[1..3] mp[1..3] mn[1..3] mnc[1..3] : Ring
*@ note over mp4 mn4 : Buffer
.model nch nmos
.model pch pmos
.subckt vco vctl osc vdd vss
MB1 pb vctl vss vss nch W=2u L=0.5u
MB2 pb pb vdd vdd pch W=4u L=0.5u
MPC1 sp1 pb vdd vdd pch W=4u L=0.5u
MP1 n1 n3 sp1 vdd pch W=2u L=0.15u
MN1 n1 n3 sn1 vss nch W=1u L=0.15u
MNC1 sn1 vctl vss vss nch W=2u L=0.5u
MPC2 sp2 pb vdd vdd pch W=4u L=0.5u
MP2 n2 n1 sp2 vdd pch W=2u L=0.15u
MN2 n2 n1 sn2 vss nch W=1u L=0.15u
MNC2 sn2 vctl vss vss nch W=2u L=0.5u
MPC3 sp3 pb vdd vdd pch W=4u L=0.5u
MP3 n3 n2 sp3 vdd pch W=2u L=0.15u
MN3 n3 n2 sn3 vss nch W=1u L=0.15u
MNC3 sn3 vctl vss vss nch W=2u L=0.5u
MP4 osc n3 vdd vdd pch W=4u L=0.15u
MN4 osc n3 vss vss nch W=2u L=0.15u
.ends
