#!/usr/bin/env python3
"""P8X Eagle generator. Emits schematic+board pairs for all 7 boards, each in its
own subdirectory:
  backplane/p8x-backplane.sch/.brd      (rev C, NSLOT slots; KiCad build is the routed one)
  memory-card/p8x-memory-card.sch/.brd  (rev C, placed + planes, signals unrouted)
  control-card/p8x-control-card.sch/.brd
  regbank-card/p8x-regbank-card.sch/.brd
  alu-card/p8x-alu-card.sch/.brd
  io-card/p8x-io-card.sch/.brd
  cf-card/p8x-cf-card.sch/.brd
Board stack: Top(1) signals / Route2(2) GND plane / Route15(15) +5V plane / Bottom(16) signals.
Output: each board's .sch/.brd pair goes in its own subdirectory of the current
working directory (e.g. control-card/p8x-control-card.sch), so run from hardware/.
NOTE: new device pin numbers require a datasheet verification pass before fab (tracked in BACKLOG)."""

import os
G=2.54; PIN_X=17.78; STUB=5.08

# ===================== BUS =====================================================
def busnet(pin):
    r,n=pin[0],int(pin[1:])
    if n in (1,2): return "VCC"
    if n in (31,32): return "GND"
    if r=="B":
        if n in (27,28,29,30): return {27:"CLRC",28:"BSEL",29:"IRQ",30:"SPARE11"}[n]
        # B3-26: alternate ground guard (odd pins) / spare line (even pins). The
        # odd-pin grounds still shield between the data bus (row A) and address
        # bus (row C); the 12 even pins are SPARE12..23 — usable later with no
        # backplane respin.
        if 3<=n<=26 and n%2==0: return "SPARE%d"%(12+(n-4)//2)
        return "GND"
    if r=="A":
        if 3<=n<=10: return "D%d"%(n-3)
        if n==11: return "-RES"
        if 12<=n<=15: return "DOE%d"%(n-12)
        if 16<=n<=19: return "DLD%d"%(n-16)
        return {20:"PSEL0",21:"PSEL1",22:"PINC",23:"PDEC",24:"CLK",25:"CLKB",26:"LDF",
                27:"FC",28:"FZ",29:"FN",30:"FV"}.get(n)
    if 3<=n<=18: return "A%d"%(n-3)
    if 19<=n<=22: return "ALUS%d"%(n-19)
    # rev C3: C27-30 + B27 carry the rev-B control signals. B28=BSEL (rev C: ALU
    # B-input mux select); B29=IRQ (rev C, reserved for the interrupt controller);
    # SPARE11 remains on B30
    return {23:"ALUM",24:"CIN",25:"SH0",26:"SH1",
            27:"PSEL2",28:"LDZN",29:"SHCIN",30:"SETC"}.get(n,"SPARE%d"%(n-27+4))

ALLPINS=["%s%d"%(r,n) for r in "ABC" for n in range(1,33)]

# Only write/validate the .sch/.brd files when this module is RUN directly.
# Importing it (renderers use busnet/DEV/CARDS) must have NO filesystem side
# effects — otherwise an `import gen_eagle` from any CWD scatters board files.
# The net/CARDS data is still built on import; only the file emission is gated.
EMIT = (__name__ == "__main__")

# ===================== PACKAGES ================================================
def dip_pads(n,rowsep):
    half=n//2; p=[]
    for k in range(1,n+1):
        if k<=half: x,y=0,-G*(k-1)
        else: x,y=rowsep,-G*(n-k)
        p.append((str(k),x,y,0.8128,1.6))
    return p

PKG={
 "DIP8":  dip_pads(8,7.62),
 "DIP14": dip_pads(14,7.62), "DIP16": dip_pads(16,7.62),
 "DIP20": dip_pads(20,7.62), "DIP24W": dip_pads(24,15.24),
 "DIP28W": dip_pads(28,15.24), "DIP40": dip_pads(40,15.24),  # 600-mil DIP-40 (ATmega1284P)
 # 300-mil skinny DIP-28. NOT interchangeable with DIP28W (600 mil): the
 # MCP23S17-E/SP is SPDIP, so DIP28W would leave it unable to reach its pads.
 "DIP28N": dip_pads(28,7.62),
 # Pico module on 2x20 headers: 0.1" pitch, rows 0.7" (17.78 mm) apart.
 # dip_pads numbering matches the board: 1-20 down the left, 21-40 up the right.
 "PICO40": dip_pads(40,17.78),
 # DIN 41612 96-pin footprints from Eagle's con-vg library (geometry baked in so
 # the generator stays self-contained). Rows A/B/C at x=-2.54/0/+2.54, 32 positions
 # from y=+39.37 at 2.54mm pitch; octagon pads drill 0.9144 (round here — cosmetic);
 # two mounting holes at x=-0.3048, y=±45.0, drill 2.794. Backplane = FABC96S
 # (female vertical), card = MABC96R (male right-angle); both share this pad map.
 "FABC96S": [(pin,{"A":-2.54,"B":0.0,"C":2.54}[pin[0]],39.37-G*(int(pin[1:])-1),0.9144,1.524) for pin in ALLPINS]
            + [("MH1",-0.3048,45.0,2.794,2.794),("MH2",-0.3048,-45.0,2.794,2.794)],
 "MABC96R": [(pin,{"A":-2.54,"B":0.0,"C":2.54}[pin[0]],39.37-G*(int(pin[1:])-1),0.9144,1.524) for pin in ALLPINS]
            + [("MH1",-0.3048,45.0,2.794,2.794),("MH2",-0.3048,-45.0,2.794,2.794)],
 "SIP9":  [(str(k),0,-G*(k-1),0.8,1.6) for k in range(1,10)],
 "SIP16": [(str(k),0,-2.54*k,0.8,1.6) for k in range(1,17)],
 "R_AXIAL": [("1",0,0,0.8,1.6),("2",10.16,0,0.8,1.6)],
 "C_DISC":  [("1",0,0,0.9,1.8),("2",0,-5.08,0.9,1.8)],   # 0.2" (5.08mm) lead pitch
 "C_DISC1": [("1",0,0,0.9,1.8),("2",0,-2.54,0.9,1.8)],   # 0.1" (2.54mm) lead pitch — 100nF bypass caps
 "CP_RADIAL":[("1",0,0,0.9,1.8),("2",0,-5.08,0.9,1.8)],
 "TB4":  [(str(k+1),0,-5.08*k,1.3,3.0) for k in range(4)],
 "LED5": [("2",0,0,0.9,1.8),("1",2.54,0,0.9,1.8)],
 "OSC4": [("1",0,0,0.8,1.6),("7",0,-15.24,0.8,1.6),("8",7.62,-15.24,0.8,1.6),("14",7.62,0,0.8,1.6)],
 "HDR4": [(str(k+1),0,-2.54*k,0.9,1.8) for k in range(4)],
 "HDR3": [(str(k+1),0,-2.54*k,0.9,1.8) for k in range(3)],
 "SW2P": [("1",0,0,1.0,1.9),("2",5.08,0,1.0,1.9)],
 "HDR40": [(str(k+1),2.54*(k%2),-2.54*(k//2),0.9,1.7) for k in range(40)],
 "HDR10": [(str(k+1),2.54*(k%2),-2.54*(k//2),0.9,1.7) for k in range(10)],
 # peripheral-card connectors (stage 2). DSUB9 = DE9 pin pattern (5 top / 4 bottom
 # staggered); HDR2X3 = 2col x 3row (row-major, left col = 1,3,5); MINIDIN6 = a
 # 1x6 header stand-in for the PS/2 socket (SUB -- real MiniDIN-6 land later).
 "DSUB9": [(str(k),2.77*(k-1),0,1.0,2.0) for k in range(1,6)]
        + [(str(k),2.77*(k-6)+1.385,-2.84,1.0,2.0) for k in range(6,10)],
 "HDR2X3": [(str(k+1),2.54*(k%2),-2.54*(k//2),0.9,1.7) for k in range(6)],
 "MINIDIN6": [(str(k+1),0,-2.54*k,0.9,1.8) for k in range(6)],
}

# Extra silkscreen geometry per package, beyond the standard >NAME/>VALUE text.
# Layer 21 = tPlace (top silkscreen). CP_RADIAL gets a '+' beside pad 1 (the
# positive pin, pm "+"->"1") so electrolytic / coin-cell polarity is on the board.
PKG_SILK={
 "CP_RADIAL":[
   '<wire x1="1.90" y1="0" x2="3.30" y2="0" width="0.3048" layer="21"/>',
   '<wire x1="2.60" y1="-0.70" x2="2.60" y2="0.70" width="0.3048" layer="21"/>'],
}

# ===================== DEVICES =================================================
def gates14():
    return dict(L=["1A","1B","2A","2B","3A","3B","4A","4B"],
                R=["1Y","2Y","3Y","4Y","VCC","GND"],
                pm={"1A":"1","1B":"2","1Y":"3","2A":"4","2B":"5","2Y":"6","GND":"7",
                    "3Y":"8","3A":"9","3B":"10","4Y":"11","4A":"12","4B":"13","VCC":"14"},pkg="DIP14")

DEV={
 "MEM28K8": dict(L=["A%d"%i for i in range(15)],
   R=["IO%d"%i for i in range(8)]+["!CE","!OE","!WE","VCC","GND"],
   pm={"A14":"1","A12":"2","A7":"3","A6":"4","A5":"5","A4":"6","A3":"7","A2":"8","A1":"9","A0":"10",
       "IO0":"11","IO1":"12","IO2":"13","GND":"14","IO3":"15","IO4":"16","IO5":"17","IO6":"18","IO7":"19",
       "!CE":"20","A10":"21","!OE":"22","A11":"23","A9":"24","A8":"25","A13":"26","!WE":"27","VCC":"28"},
   pkg="DIP28W"),
 "74245": dict(L=["DIR"]+["A%d"%i for i in range(8)]+["!OE"],
   R=["B%d"%i for i in range(8)]+["VCC","GND"],
   pm={"DIR":"1","A0":"2","A1":"3","A2":"4","A3":"5","A4":"6","A5":"7","A6":"8","A7":"9","GND":"10",
       "B7":"11","B6":"12","B5":"13","B4":"14","B3":"15","B2":"16","B1":"17","B0":"18","!OE":"19","VCC":"20"},
   pkg="DIP20"),
 "7430": dict(L=list("ABCDEFGH"),R=["Y","VCC","GND"],
   pm={"A":"1","B":"2","C":"3","D":"4","E":"5","F":"6","GND":"7","Y":"8","G":"11","H":"12","VCC":"14"},pkg="DIP14"),
 "74138": dict(L=["A","B","C","G1","!G2A","!G2B"],
   R=["Y%d"%i for i in range(8)]+["VCC","GND"],
   pm={"A":"1","B":"2","C":"3","!G2A":"4","!G2B":"5","G1":"6","Y7":"7","GND":"8","Y6":"9","Y5":"10",
       "Y4":"11","Y3":"12","Y2":"13","Y1":"14","Y0":"15","VCC":"16"},pkg="DIP16"),
 "GATES14": gates14(),
 "DIN96": dict(L=["A%d"%i for i in range(1,33)]+["B%d"%i for i in range(1,33)],
   R=["C%d"%i for i in range(1,33)],pm={p:p for p in ALLPINS},pkg="FABC96S"),
 "CAP":  dict(L=["1"],R=["2"],pm={"1":"1","2":"2"},pkg="C_DISC"),
 # 100nF bypass/decoupling caps: identical symbol to CAP, but 0.1" lead pitch.
 "CAP1": dict(L=["1"],R=["2"],pm={"1":"1","2":"2"},pkg="C_DISC1"),
 "CAPP": dict(L=["+"],R=["-"],pm={"+":"1","-":"2"},pkg="CP_RADIAL"),
 # rev C RTC (DS1302, DIP8) + its 32.768kHz tuning-fork crystal and backup coin
 # cell. XTAL32/COIN reuse generic 2-pin THT footprints as placeholders — VERIFY
 # the physical land pattern against the parts you buy before fab.
 "DS1302": dict(L=["X1","X2","CE","IO","SCLK"],R=["VCC2","GND","VCC1"],
   pm={"VCC2":"1","X1":"2","X2":"3","GND":"4","CE":"5","IO":"6","SCLK":"7","VCC1":"8"},pkg="DIP8"),
 "XTAL32": dict(L=["1"],R=["2"],pm={"1":"1","2":"2"},pkg="C_DISC"),
 "COIN":   dict(L=["+"],R=["-"],pm={"+":"1","-":"2"},pkg="CP_RADIAL"),
 "RES":  dict(L=["1"],R=["2"],pm={"1":"1","2":"2"},pkg="R_AXIAL"),
 "SIP9": dict(L=["COM"],R=["R%d"%i for i in range(1,9)],
   pm=dict([("COM","1")]+[("R%d"%i,str(i+1)) for i in range(1,9)]),pkg="SIP9"),
 "TB4":  dict(L=["1","2"],R=["3","4"],pm={str(k):str(k) for k in range(1,5)},pkg="TB4"),
 "LED":  dict(L=["A"],R=["K"],pm={"A":"2","K":"1"},pkg="LED5"),
}

def D(name,L,R,pm,pkg): DEV[name]=dict(L=L,R=R,pm=pm,pkg=pkg)

# Card edge connector: same electrical part as the backplane DIN96, but the
# MABC96R (male right-angle) footprint instead of FABC96S (female vertical).
DEV["DIN96C"]={**DEV["DIN96"],"pkg":"MABC96R"}

D("74161",["!CLR","CLK","A","B","C","D","ENP","!LOAD","ENT"],
  ["QA","QB","QC","QD","RCO","VCC","GND"],
  {"!CLR":"1","CLK":"2","A":"3","B":"4","C":"5","D":"6","ENP":"7","GND":"8","!LOAD":"9",
   "ENT":"10","QD":"11","QC":"12","QB":"13","QA":"14","RCO":"15","VCC":"16"},"DIP16")
D("74169",["UD","CLK","A","B","C","D","!ENP","!LOAD","!ENT"],
  ["QA","QB","QC","QD","!RCO","VCC","GND"],
  {"UD":"1","CLK":"2","A":"3","B":"4","C":"5","D":"6","!ENP":"7","GND":"8","!LOAD":"9",
   "!ENT":"10","QD":"11","QC":"12","QB":"13","QA":"14","!RCO":"15","VCC":"16"},"DIP16")
PM374={"!OC":"1","Q1":"2","D1":"3","D2":"4","Q2":"5","Q3":"6","D3":"7","D4":"8","Q4":"9",
 "GND":"10","CLK":"11","Q5":"12","D5":"13","D6":"14","Q6":"15","Q7":"16","D7":"17","D8":"18",
 "Q8":"19","VCC":"20"}
D("74374",["!OC","CLK"]+["D%d"%i for i in range(1,9)],
  ["Q%d"%i for i in range(1,9)]+["VCC","GND"],PM374,"DIP20")
PM377=dict(PM374); PM377["!E"]=PM377.pop("!OC")
D("74377V2",["!E","CLK"]+["D%d"%i for i in range(1,9)],
  ["Q%d"%i for i in range(1,9)]+["VCC","GND"],PM377,"DIP20")
D("74151",["A","B","C"]+["D%d"%i for i in range(8)]+["!G"],
  ["Y","!W","VCC","GND"],
  {"D3":"1","D2":"2","D1":"3","D0":"4","Y":"5","!W":"6","!G":"7","GND":"8","C":"9","B":"10",
   "A":"11","D7":"12","D6":"13","D5":"14","D4":"15","VCC":"16"},"DIP16")
D("HEX14",["1A","2A","3A","4A","5A","6A"],["1Y","2Y","3Y","4Y","5Y","6Y","VCC","GND"],
  {"1A":"1","1Y":"2","2A":"3","2Y":"4","3A":"5","3Y":"6","GND":"7","4Y":"8","4A":"9",
   "5Y":"10","5A":"11","6Y":"12","6A":"13","VCC":"14"},"DIP14")
D("7474",["!1CLR","1D","1CLK","!1PRE","!2CLR","2D","2CLK","!2PRE"],
  ["1Q","!1Q","2Q","!2Q","VCC","GND"],
  {"!1CLR":"1","1D":"2","1CLK":"3","!1PRE":"4","1Q":"5","!1Q":"6","GND":"7","!2Q":"8",
   "2Q":"9","!2PRE":"10","2CLK":"11","2D":"12","!2CLR":"13","VCC":"14"},"DIP14")
D("7402",["1A","1B","2A","2B","3A","3B","4A","4B"],["1Y","2Y","3Y","4Y","VCC","GND"],
  {"1Y":"1","1A":"2","1B":"3","2Y":"4","2A":"5","2B":"6","GND":"7","3A":"8","3B":"9",
   "3Y":"10","4A":"11","4B":"12","4Y":"13","VCC":"14"},"DIP14")
D("7410",["1A","1B","1C","2A","2B","2C","3A","3B","3C"],["1Y","2Y","3Y","VCC","GND"],
  {"1A":"1","1B":"2","2A":"3","2B":"4","2C":"5","2Y":"6","GND":"7","3Y":"8","3A":"9",
   "3B":"10","3C":"11","1Y":"12","1C":"13","VCC":"14"},"DIP14")
D("28C64",["A%d"%i for i in range(13)],
  ["IO%d"%i for i in range(8)]+["!CE","!OE","!WE","RDY","NC26","VCC","GND"],
  {"RDY":"1","A12":"2","A7":"3","A6":"4","A5":"5","A4":"6","A3":"7","A2":"8","A1":"9",
   "A0":"10","IO0":"11","IO1":"12","IO2":"13","GND":"14","IO3":"15","IO4":"16","IO5":"17",
   "IO6":"18","IO7":"19","!CE":"20","A10":"21","!OE":"22","A11":"23","A9":"24","A8":"25",
   "NC26":"26","!WE":"27","VCC":"28"},"DIP28W")
D("74139",["!G1","A1","B1","!G2","A2","B2"],
  ["1Y0","1Y1","1Y2","1Y3","2Y0","2Y1","2Y2","2Y3","VCC","GND"],
  {"!G1":"1","A1":"2","B1":"3","1Y0":"4","1Y1":"5","1Y2":"6","1Y3":"7","GND":"8",
   "2Y3":"9","2Y2":"10","2Y1":"11","2Y0":"12","B2":"13","A2":"14","!G2":"15","VCC":"16"},"DIP16")
D("74257",["S","A1","B1","A2","B2","A3","B3","A4","B4","!OE"],
  ["Y1","Y2","Y3","Y4","VCC","GND"],
  {"S":"1","A1":"2","B1":"3","Y1":"4","A2":"5","B2":"6","Y2":"7","GND":"8","Y3":"9",
   "B3":"10","A3":"11","Y4":"12","B4":"13","A4":"14","!OE":"15","VCC":"16"},"DIP16")
D("74244",["!G1","A1","A2","A3","A4","!G2","A5","A6","A7","A8"],
  ["Y1","Y2","Y3","Y4","Y5","Y6","Y7","Y8","VCC","GND"],
  {"!G1":"1","A1":"2","Y8":"3","A2":"4","Y7":"5","A3":"6","Y6":"7","A4":"8","Y5":"9",
   "GND":"10","A5":"11","Y4":"12","A6":"13","Y3":"14","A7":"15","Y2":"16","A8":"17",
   "Y1":"18","!G2":"19","VCC":"20"},"DIP20")
D("74157",["S","A1","B1","A2","B2","A3","B3","A4","B4","!G"],
  ["Y1","Y2","Y3","Y4","VCC","GND"],
  {"S":"1","A1":"2","B1":"3","Y1":"4","A2":"5","B2":"6","Y2":"7","GND":"8","Y3":"9",
   "B3":"10","A3":"11","Y4":"12","B4":"13","A4":"14","!G":"15","VCC":"16"},"DIP16")
D("74175",["!CLR","CLK","D1","D2","D3","D4"],
  ["Q1","!Q1","Q2","!Q2","Q3","!Q3","Q4","!Q4","VCC","GND"],
  {"!CLR":"1","Q1":"2","!Q1":"3","D1":"4","D2":"5","!Q2":"6","Q2":"7","GND":"8","CLK":"9",
   "Q3":"10","!Q3":"11","D3":"12","D4":"13","!Q4":"14","Q4":"15","VCC":"16"},"DIP16")
D("74260",["A1","B1","C1","D1","E1","A2","B2","C2","D2","E2"],["Y1","Y2","VCC","GND"],
  # SN74x260 datasheet pinout (the input/output split is non-obvious):
  #   1=1A 2=1B 3=2A 4=2B 5=2C 6=2Y 7=GND 8=1Y 9=2D 10=2E 11=1C 12=1D 13=1E 14=VCC
  {"A1":"1","B1":"2","A2":"3","B2":"4","C2":"5","Y2":"6","GND":"7","Y1":"8","D2":"9",
   "E2":"10","C1":"11","D1":"12","E1":"13","VCC":"14"},"DIP14")
D("74181",["A0","B0","A1","B1","A2","B2","A3","B3","S0","S1","S2","S3","M","CN"],
  ["F0","F1","F2","F3","CN4","!P","!G","AEB","VCC","GND"],
  {"B0":"1","A0":"2","S3":"3","S2":"4","S1":"5","S0":"6","CN":"7","M":"8","F0":"9",
   "F1":"10","F2":"11","GND":"12","F3":"13","AEB":"14","!P":"15","CN4":"16","!G":"17",
   "B3":"18","A3":"19","B2":"20","A2":"21","B1":"22","A1":"23","VCC":"24"},"DIP24W")
D("74182",["!P0","!G0","!P1","!G1","!P2","!G2","!P3","!G3","CN"],
  ["CNX","CNY","CNZ","!P","!G","VCC","GND"],
  {"!G1":"1","!P1":"2","!G0":"3","!P0":"4","!G3":"5","!P3":"6","!P":"7","GND":"8",
   "CNZ":"9","!G":"10","CNY":"11","CNX":"12","CN":"13","!P2":"14","!G2":"15","VCC":"16"},"DIP16")
D("6850",["D%d"%i for i in range(8)]+["CS0","CS1","!CS2","RS","RW","E"],
  ["TXD","RXD","TXCLK","RXCLK","!RTS","!CTS","!DCD","!IRQ","VCC","GND"],
  {"GND":"1","RXD":"2","RXCLK":"3","TXCLK":"4","!RTS":"5","TXD":"6","!IRQ":"7","CS0":"8",
   "!CS2":"9","CS1":"10","RS":"11","VCC":"12","RW":"13","E":"14","D7":"15","D6":"16",
   "D5":"17","D4":"18","D3":"19","D2":"20","D1":"21","D0":"22","!DCD":"23","!CTS":"24"},"DIP24W")
D("MAX232",["C1P","C1M","C2P","C2M","T1IN","T2IN","R1OUT","R2OUT"],
  ["VP","VM","T1OUT","T2OUT","R1IN","R2IN","VCC","GND"],
  {"C1P":"1","VP":"2","C1M":"3","C2P":"4","C2M":"5","VM":"6","T2OUT":"7","R2IN":"8",
   "R2OUT":"9","T2IN":"10","T1IN":"11","R1OUT":"12","R1IN":"13","T1OUT":"14","GND":"15",
   "VCC":"16"},"DIP16")
D("OSC",["NC1"],["OUT","VCC","GND"],{"NC1":"1","GND":"7","OUT":"8","VCC":"14"},"OSC4")
D("HDR4",["1","2","3","4"],[],{str(k):str(k) for k in range(1,5)},"HDR4")
D("HDR3",["1","2","3"],[],{str(k):str(k) for k in range(1,4)},"HDR3")
D("SW2",["1"],["2"],{"1":"1","2":"2"},"SW2P")
D("DIP8SW",["A%d"%i for i in range(1,9)],["B%d"%i for i in range(1,9)],
  dict([("A%d"%i,str(i)) for i in range(1,9)]+[("B%d"%i,str(17-i)) for i in range(1,9)]),"DIP16")
D("RNISO8",["A%d"%i for i in range(1,9)],["B%d"%i for i in range(1,9)],
  dict([("A%d"%i,str(2*i-1)) for i in range(1,9)]+[("B%d"%i,str(2*i)) for i in range(1,9)]),"SIP16")
# Same electrical part as RNISO8 (8 isolated resistors) but in a 16-pin DIP: R_i
# between pin i and pin (17-i), the standard isolated-DIP-network pinout (same as
# DIP8SW / LEDARR8). Used for LED-current-limit and other 8-way isolated banks.
D("RNISO8D",["A%d"%i for i in range(1,9)],["B%d"%i for i in range(1,9)],
  dict([("A%d"%i,str(i)) for i in range(1,9)]+[("B%d"%i,str(17-i)) for i in range(1,9)]),"DIP16")
D("LEDARR8",["A%d"%i for i in range(1,9)],["K%d"%i for i in range(1,9)],
  dict([("A%d"%i,str(i)) for i in range(1,9)]+[("K%d"%i,str(17-i)) for i in range(1,9)]),"DIP16")
D("IDE40",[str(k) for k in range(1,41,2)],[str(k) for k in range(2,41,2)],
  {str(k):str(k) for k in range(1,41)},"HDR40")
# ---- peripheral-card connectors + MCU (stage 2) -----------------------------
D("DSUB9F",[str(k) for k in range(1,10)],[],{str(k):str(k) for k in range(1,10)},"DSUB9")  # DB9 female (socket)
D("MINIDIN6",[str(k) for k in range(1,7)]+["SH"],[],{**{str(k):str(k) for k in range(1,7)},"SH":"SH"},"MINIDIN6")  # PS/2 mini-DIN-6 (+ shield tabs)
D("JMP2X3",[str(k) for k in range(1,7)],[],{str(k):str(k) for k in range(1,7)},"HDR2X3")    # RX/TX swap block
# ATmega328P (DIP-28 narrow): PS/2 signal processor. Standard AVR DIP pinout.
D("ATMEGA328",
  ["!RESET","PD0","PD1","PD2","PD3","PD4","PB6","PB7","PD5","PD6","PD7",
   "PB0","PB1","PB2","PB3","PB4","PB5","AREF","PC0","PC1","PC2","PC3","PC4","PC5"],
  ["VCC","AVCC","GND","GND2"],
  {"!RESET":"1","PD0":"2","PD1":"3","PD2":"4","PD3":"5","PD4":"6","VCC":"7","GND":"8",
   "PB6":"9","PB7":"10","PD5":"11","PD6":"12","PD7":"13","PB0":"14","PB1":"15","PB2":"16",
   "PB3":"17","PB4":"18","PB5":"19","AVCC":"20","AREF":"21","GND2":"22","PC0":"23","PC1":"24",
   "PC2":"25","PC3":"26","PC4":"27","PC5":"28"},"DIP28N")
# 74HC688 8-bit magnitude comparator -- the PS/2 window ($FF58-5F) address compare.
D("74688",["!G","P0","Q0","P1","Q1","P2","Q2","P3","Q3","Q4","P4","Q5","P5","Q6","P6","Q7","P7"],
  ["!PEQ","VCC","GND"],
  {"!G":"1","P0":"2","Q0":"3","P1":"4","Q1":"5","P2":"6","Q2":"7","P3":"8","Q3":"9","GND":"10",
   "Q4":"11","P4":"12","Q5":"13","P5":"14","Q6":"15","P6":"16","Q7":"17","P7":"18","!PEQ":"19","VCC":"20"},"DIP20")
# ATmega1284P (PDIP-40, 0.6"): PS/2 signal processor. 32 GPIO (4 full ports) leaves
# ~12 spare after the bus bridge -- enough to drive the status LEDs straight off the
# MCU and leave room for host->device TX + an IRQ line (no 74123 one-shot needed).
# SPI/ICSP is on PB5(MOSI)/PB6(MISO)/PB7(SCK). Internal RC osc -> XTAL pins unused.
D("ATMEGA1284",
  ["PB0","PB1","PB2","PB3","PB4","PB5","PB6","PB7","!RESET","XTAL2","XTAL1",
   "PD0","PD1","PD2","PD3","PD4","PD5","PD6","PD7","PC0","PC1","PC2","PC3","PC4","PC5",
   "PC6","PC7","AREF","PA7","PA6","PA5","PA4","PA3","PA2","PA1","PA0"],
  ["VCC","GND","AVCC","GND2"],
  {"PB0":"1","PB1":"2","PB2":"3","PB3":"4","PB4":"5","PB5":"6","PB6":"7","PB7":"8",
   "!RESET":"9","VCC":"10","GND":"11","XTAL2":"12","XTAL1":"13","PD0":"14","PD1":"15",
   "PD2":"16","PD3":"17","PD4":"18","PD5":"19","PD6":"20","PD7":"21","PC0":"22","PC1":"23",
   "PC2":"24","PC3":"25","PC4":"26","PC5":"27","PC6":"28","PC7":"29","AVCC":"30","GND2":"31",
   "AREF":"32","PA7":"33","PA6":"34","PA5":"35","PA4":"36","PA3":"37","PA2":"38","PA1":"39",
   "PA0":"40"},"DIP40")

# ---- bustest-card parts -----------------------------------------------------
# MCP23S17: 16-bit SPI I/O expander, per-pin direction + per-pin pull-up, 5 V.
# Pinout verified against the Microchip datasheet (DS20001952): GPB0-7 = 1-8,
# VDD 9, VSS 10, CS 11, SCK 12, SI 13, SO 14, A0-2 = 15-17, RESET 18, INTB 19,
# INTA 20, GPA0-7 = 21-28. Package is SPDIP (300 mil) -> DIP28N, NOT DIP28W.
D("MCP23S17",
  ["!CS","SCK","SI","A0","A1","A2","!RESET"],
  ["GPA%d"%i for i in range(8)]+["GPB%d"%i for i in range(8)]+["SO","!INTA","!INTB","VDD","VSS"],
  dict([("GPB%d"%i,str(i+1)) for i in range(8)]
     + [("VDD","9"),("VSS","10"),("!CS","11"),("SCK","12"),("SI","13"),("SO","14"),
        ("A0","15"),("A1","16"),("A2","17"),("!RESET","18"),("!INTB","19"),("!INTA","20")]
     + [("GPA%d"%i,str(i+21)) for i in range(8)]),
  "DIP28N")

# Raspberry Pi Pico (RP2040) as a socketed 2x20 module: two rows of 20 at 17.78 mm
# (0.7"), pins 1-20 down one side and 21-40 back up the other. Power pins
# verified against the official pinout: VBUS 40, VSYS 39, 3V3_EN 37, 3V3(OUT) 36,
# AGND 33, GND 3/8/13/18/23/28/38, pin 1 = GP0. Every ground pin is named
# (GND, GND8..GND38) so all of them reach the plane (2026-10-24; before, only 3
# and 33 were netted).
_PICO_GND = ["GND8","GND13","GND18","GND23","GND28","GND38"]
D("PICO",
  ["VBUS","VSYS","!RUN","3V3EN"],
  ["GP%d"%i for i in range(23)]+["GP26","GP27","GP28","3V3OUT","ADCVREF","AGND","GND"]+_PICO_GND,
  dict([(g,g[3:]) for g in _PICO_GND]+[("GP0","1"),("GP1","2"),("GND","3"),("GP2","4"),("GP3","5"),("GP4","6"),
        ("GP5","7"),("GP6","9"),("GP7","10"),("GP8","11"),("GP9","12"),
        ("GP10","14"),("GP11","15"),("GP12","16"),("GP13","17"),
        ("GP14","19"),("GP15","20"),("GP16","21"),("GP17","22"),
        ("GP18","24"),("GP19","25"),("GP20","26"),("GP21","27"),
        ("GP22","29"),("!RUN","30"),("GP26","31"),("GP27","32"),("AGND","33"),
        ("GP28","34"),("ADCVREF","35"),("3V3OUT","36"),("3V3EN","37"),
        ("VSYS","39"),("VBUS","40")]),
  "PICO40")

# 2x5 probe header: 8 high-Z probe lines + 2 GND, ribbon fanned to grabbers.
D("HDR10",[str(k) for k in range(1,11)],[],{str(k):str(k) for k in range(1,11)},"HDR10")

# ===================== XML HELPERS =============================================
# The COMPLETE standard EAGLE layer table (number, name, color, fill). Real
# Eagle .sch/.brd files carry the full set in every drawing; emitting only a
# subset makes Fusion remap on import (text lands on auto-named layers). Use the
# same full table for both schematic and board so nothing is remapped.
LAYERS=[(1,"Top",4,1),(2,"Route2",1,1),(3,"Route3",4,1),(4,"Route4",1,1),(5,"Route5",4,1),
 (6,"Route6",1,1),(7,"Route7",4,1),(8,"Route8",1,1),(9,"Route9",4,1),(10,"Route10",1,1),
 (11,"Route11",4,1),(12,"Route12",1,1),(13,"Route13",4,1),(14,"Route14",1,1),(15,"Route15",4,1),
 (16,"Bottom",1,1),(17,"Pads",2,1),(18,"Vias",2,1),(19,"Unrouted",6,1),(20,"Dimension",24,1),
 (21,"tPlace",7,1),(22,"bPlace",7,1),(23,"tOrigins",15,1),(24,"bOrigins",15,1),
 (25,"tNames",7,1),(26,"bNames",7,1),(27,"tValues",7,1),(28,"bValues",7,1),
 (29,"tStop",7,3),(30,"bStop",7,6),(31,"tCream",7,4),(32,"bCream",7,5),
 (33,"tFinish",6,3),(34,"bFinish",6,6),(35,"tGlue",7,4),(36,"bGlue",7,5),
 (37,"tTest",7,1),(38,"bTest",7,1),(39,"tKeepout",4,11),(40,"bKeepout",1,11),
 (41,"tRestrict",4,10),(42,"bRestrict",1,10),(43,"vRestrict",2,10),(44,"Drills",7,1),
 (45,"Holes",7,1),(46,"Milling",3,1),(47,"Measures",7,1),(48,"Document",7,1),
 (49,"Reference",7,1),(51,"tDocu",7,1),(52,"bDocu",7,1),
 (88,"SimResults",9,1),(89,"SimProbes",9,1),(90,"Modules",5,1),(91,"Nets",2,1),
 (92,"Busses",1,1),(93,"Pins",2,1),(94,"Symbols",4,1),(95,"Names",7,1),(96,"Values",7,1),
 (97,"Info",7,1),(98,"Guide",6,1)]
SCH_LAYERS=BRD_LAYERS=LAYERS

def hdr(layers,grid=0.1):
    # `grid` is the editor snap grid in inches. Schematics keep the 0.1" default;
    # boards pass 0.05" so hand placement/routing in Fusion snaps to a 50-mil grid.
    o=['<?xml version="1.0" encoding="utf-8"?>','<!DOCTYPE eagle SYSTEM "eagle.dtd">',
       '<eagle version="9.6.2">','<drawing>',
       '<settings><setting alwaysvectorfont="no"/><setting verticaltext="up"/></settings>',
       f'<grid distance="{grid:g}" unitdist="inch" unit="inch" style="lines" multiple="1" display="no" altdistance="0.01" altunitdist="inch" altunit="inch"/>',
       '<layers>']
    for n,nm,c,f in layers:
        o.append(f'<layer number="{n}" name="{nm}" color="{c}" fill="{f}" visible="yes" active="yes"/>')
    o.append('</layers>')
    return o

def _w(x1,y1,x2,y2): return f'<wire x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" width="0.254" layer="94"/>'
def _passive_art():
    """ANSI/US 2-pin discrete symbol art as (x1,y1,x2,y2) segments, drawn
    horizontally between the pin inner-ends at x=-12.7 / +12.7. Shared by the
    Eagle library (lib_xml) and the schematic-PDF renderer."""
    zz=[(-7.62,0),(-6.35,1.78),(-3.81,-1.78),(-1.27,1.78),(1.27,-1.78),(3.81,1.78),(6.35,-1.78),(7.62,0)]
    res=[(-12.7,0,-7.62,0),(7.62,0,12.7,0)]+[zz[i]+zz[i+1] for i in range(len(zz)-1)]   # US zig-zag
    cap=[(-12.7,0,-1.27,0),(1.27,0,12.7,0),(-1.27,-3.81,-1.27,3.81),(1.27,-3.81,1.27,3.81)]
    plus=[(-5.59,3.81,-3.56,3.81),(-4.57,2.79,-4.57,4.83)]                              # "+" mark
    capp=[(-12.7,0,-1.27,0),(1.78,0,12.7,0),(-1.27,-3.81,-1.27,3.81),(1.78,-3.81,1.78,3.81)]+plus
    led=[(-12.7,0,-2.54,0),(2.54,0,12.7,0),
         (-2.54,2.54,-2.54,-2.54),(-2.54,2.54,2.54,0),(-2.54,-2.54,2.54,0),   # anode triangle ->
         (2.54,-2.54,2.54,2.54),                                              # cathode bar
         (1.02,3.05,3.05,5.08),(3.05,5.08,2.03,4.83),(3.05,5.08,2.79,4.06),   # light arrow 1
         (3.56,2.54,5.59,4.57),(5.59,4.57,4.57,4.32),(5.59,4.57,5.33,3.56)]   # light arrow 2
    xtal=[(-12.7,0,-3.81,0),(3.81,0,12.7,0),(-3.81,-3.81,-3.81,3.81),(3.81,-3.81,3.81,3.81),
          (-1.27,-2.54,1.27,-2.54),(1.27,-2.54,1.27,2.54),(1.27,2.54,-1.27,2.54),(-1.27,2.54,-1.27,-2.54)]
    coin=[(-12.7,0,-1.27,0),(1.27,0,12.7,0),(-1.27,-3.81,-1.27,3.81),(1.27,-1.91,1.27,1.91)]+plus
    return {"RES":res,"CAP":cap,"CAP1":cap,"CAPP":capp,"LED":led,"XTAL32":xtal,"COIN":coin}
PASSIVE_ART=_passive_art()
PASSIVE_SYM={dn:[_w(*seg) for seg in segs] for dn,segs in PASSIVE_ART.items()}

def lib_xml(devnames, for_board):
    o=['<libraries><library name="p8x">','<packages>']
    pkgs=sorted({DEV[d]["pkg"] for d in devnames})
    for pk in pkgs:
        o.append(f'<package name="{pk}">')
        for (nm,x,y,dr,sz) in PKG[pk]:
            if nm.startswith("MH"):      # mounting hole: non-plated mechanical hole, not a pad
                o.append(f'<hole x="{x:.2f}" y="{y:.2f}" drill="{dr}"/>')
            else:
                o.append(f'<pad name="{nm}" x="{x:.2f}" y="{y:.2f}" drill="{dr}" diameter="{sz}"/>')
        o.append('<text x="0" y="2.54" size="1.778" layer="25">&gt;NAME</text>')    # silkscreen refdes
        o.append('<text x="0" y="-2.54" size="1.778" layer="27">&gt;VALUE</text>')   # silkscreen value
        o+=PKG_SILK.get(pk,[])                                                       # polarity marks, etc.
        o.append('</package>')
    o.append('</packages>')
    if not for_board:
        o.append('<symbols>')
        for dn in sorted(set(devnames)):
            d=DEV[dn]; L,R=d["L"],d["R"]
            o.append(f'<symbol name="{dn}">')
            if dn in PASSIVE_SYM:                       # ANSI 2-pin discrete (R/C/LED/...)
                o+=PASSIVE_SYM[dn]
                o.append('<text x="-2.54" y="4.32" size="1.778" layer="95">&gt;NAME</text>')
                o.append('<text x="-2.54" y="-6.6" size="1.778" layer="96">&gt;VALUE</text>')
                o.append(f'<pin name="{L[0]}" x="{-PIN_X}" y="0" length="middle"/>')
                o.append(f'<pin name="{R[0]}" x="{PIN_X}" y="0" length="middle" rot="R180"/>')
            else:                                       # generic box for ICs / connectors / arrays
                n=max(len(L),len(R)); y1=-G*(n-1)-G
                for (a,b,c,e) in [(-12.7,G,12.7,G),(12.7,G,12.7,y1),(12.7,y1,-12.7,y1),(-12.7,y1,-12.7,G)]:
                    o.append(f'<wire x1="{a}" y1="{b}" x2="{c}" y2="{e:.2f}" width="0.254" layer="94"/>')
                o.append(f'<text x="-12.7" y="{G+1.27:.2f}" size="1.778" layer="95">&gt;NAME</text>')
                o.append(f'<text x="-12.7" y="{y1-3.81:.2f}" size="1.778" layer="96">&gt;VALUE</text>')
                for i,p in enumerate(L):
                    o.append(f'<pin name="{p}" x="{-PIN_X}" y="{-G*i:.2f}" length="middle"/>')
                for i,p in enumerate(R):
                    o.append(f'<pin name="{p}" x="{PIN_X}" y="{-G*i:.2f}" length="middle" rot="R180"/>')
            o.append('</symbol>')
        o.append('</symbols>')
        o.append('<devicesets>')
        for dn in sorted(set(devnames)):
            d=DEV[dn]
            o.append(f'<deviceset name="{dn}" prefix="U" uservalue="yes"><gates><gate name="G$1" symbol="{dn}" x="0" y="0"/></gates>')
            o.append(f'<devices><device name="" package="{d["pkg"]}"><connects>')
            for pin,pad in d["pm"].items():
                o.append(f'<connect gate="G$1" pin="{pin}" pad="{pad}"/>')
            o.append('</connects><technologies><technology name=""/></technologies></device></devices></deviceset>')
        o.append('</devicesets>')
    o.append('</library></libraries>')
    return o

def pinpos(dev,pin):
    d=DEV[dev]
    if pin in d["L"]: return (-PIN_X,-G*d["L"].index(pin),"L")
    return (PIN_X,-G*d["R"].index(pin),"R")

def write_sch(fn,title,parts,nets,labels=None):
    o=hdr(SCH_LAYERS)
    o.append('<schematic xreflabel="%F%N/%S.%C%R" xrefpart="/%S.%C%R">')
    o+=lib_xml([p[0] for p in parts.values()],False)
    o.append('<classes><class number="0" name="default" width="0" drill="0"/></classes>')
    o.append('<parts>')
    for ref,(dev,val,x,y) in parts.items():
        o.append(f'<part name="{ref}" library="p8x" deviceset="{dev}" device="" value="{val}"/>')
    o.append('</parts><sheets><sheet><plain>')
    o.append(f'<text x="0" y="40" size="3.81" layer="97">{title}</text>')
    # Per-part annotations placed above each chip: the part NUMBER (= the Eagle
    # 'value', also in the BOM) on the Values layer, and the logical FUNCTION on
    # the Info layer. Placed explicitly so they're visible regardless of layer
    # display settings (the symbol still carries >VALUE too).
    for ref,fn_txt in (labels or {}).items():
        if ref in parts:
            _,val,x,y=parts[ref]
            o.append(f'<text x="{x-12.7:.2f}" y="{y+G+7.0:.2f}" size="1.778" layer="97">{fn_txt}</text>')
            o.append(f'<text x="{x-12.7:.2f}" y="{y+G+4.0:.2f}" size="2.032" layer="96">{val}</text>')
    o.append('</plain><instances>')
    for ref,(dev,val,x,y) in parts.items():
        o.append(f'<instance part="{ref}" gate="G$1" x="{x}" y="{y}"/>')
    o.append('</instances><busses/><nets>')
    for nn,pins in nets.items():
        o.append(f'<net name="{nn}" class="0">')
        for ref,pin in pins:
            dev=parts[ref][0]; px,py,side=pinpos(dev,pin)
            gx,gy=parts[ref][2]+px,parts[ref][3]+py
            x2=gx-STUB if side=="L" else gx+STUB
            o.append(f'<segment><pinref part="{ref}" gate="G$1" pin="{pin}"/>')
            o.append(f'<wire x1="{gx:.2f}" y1="{gy:.2f}" x2="{x2:.2f}" y2="{gy:.2f}" width="0.1524" layer="91"/>')
            o.append(f'<label x="{x2:.2f}" y="{gy+0.508:.2f}" size="1.778" layer="95"/></segment>')
        o.append('</net>')
    o.append('</nets></sheet></sheets></schematic></drawing></eagle>')
    os.makedirs(os.path.dirname(fn) or ".",exist_ok=True)
    open(fn,"w").write("\n".join(o)+"\n")

def write_brd(fn,title,parts,nets,wires,polys,W,H,vias=None,outline_only=False,unplaced=False,holes=None,
              hide_name=None,hide_val=None,center_title=False,placed=None):
    # hide_name / hide_val: refs whose silkscreen NAME (refdes) or VALUE should be
    # suppressed. The attribute is still emitted (Fusion keeps the record) but with
    # display="off" so nothing prints -- used to de-clutter parts whose meaning is
    # already obvious (e.g. LEDs labelled by function need no "LEDn", a lone diode
    # needs no "SCHOTTKY").
    hide_name=hide_name or set(); hide_val=hide_val or set()
    # unplaced: emit all parts (names+values) + the ratsnest (connectivity), but
    # parked OFF the board outline with no routing/pours — ready to place by hand.
    vias=vias or {}
    o=hdr(BRD_LAYERS,grid=0.05)
    o.append('<board><plain>')
    for (a,b,c,d) in [(0,0,W,0),(W,0,W,H),(W,H,0,H),(0,H,0,0)]:
        o.append(f'<wire x1="{a}" y1="{b}" x2="{c}" y2="{d}" width="0" layer="20"/>')
    if outline_only:
        # board dimensions only — no parts, copper, silk, pours, or signals.
        # (The <layers> defs in the header stay; they're required for a valid file.)
        o.append('</plain><libraries/>')
        o.append('<classes><class number="0" name="default" width="0" drill="0"/></classes>')
        o.append('<designrules name="default"><param name="layerSetup" value="(1*2*15*16)"/></designrules>')
        o.append('<elements/><signals/></board></drawing></eagle>')
        os.makedirs(os.path.dirname(fn) or ".",exist_ok=True)
        open(fn,"w").write("\n".join(o)+"\n")
        return
    # Board title, kept clear of the mounting holes. It used to sit at a fixed
    # (4, H-6), which on the backplane ran the text straight through the top hole
    # row (y=123, x=50/150/250). Cards pass no holes, so their title is unchanged.
    #
    # When it does collide, prefer sliding the title ALONG the hole row into the
    # gap between two holes rather than pushing it down the board: the strip level
    # with the holes is otherwise dead space, whereas anything below it is wanted
    # for parts. Falling down is kept only as the last resort for a board whose
    # holes are packed too tightly to leave a gap wide enough.
    _tsz=2.54; _tx=4.0; _ty=H-6
    _tw=len(title)*_tsz*0.75                       # approx Eagle vector-font width
    if center_title:                               # centre along the board length, near the top edge
        _tx=max(2.0,(W-_tw)/2)
    def _hits(tx,ty):
        return any(tx-hd/2 < hx < tx+_tw+hd/2 and ty-hd/2 < hy < ty+_tsz+hd/2
                   for (hx,hy,hd) in (holes or []))
    if _hits(_tx,_ty):
        row=min({hy for (_,hy,_) in holes}, key=lambda y:abs(y-_ty))  # row in the way
        rh=sorted((hx,hd) for (hx,hy,hd) in holes if hy==row)
        # Free spans along the row: board edge -> first hole -> ... -> board edge,
        # each hole masking its drill radius plus 2mm of silkscreen clearance.
        edges=[2.0]+[e for (hx,hd) in rh for e in (hx-hd/2-2.0,hx+hd/2+2.0)]+[W-2.0]
        gaps=[(edges[i+1]-edges[i],edges[i]) for i in range(0,len(edges)-1,2)]
        # Widest gap wins; ties go to the leftmost, so the title sits toward the
        # origin corner the way a title block conventionally does.
        fit=max((g for g in gaps if g[0]>=_tw),key=lambda g:(g[0],-g[1]),default=None)
        if fit:
            _tx=fit[1]+(fit[0]-_tw)/2              # centre it in the widest gap
            _ty=row-_tsz/2                         # and centre it on the hole row
        else:
            for _ in range(12):                    # fallback: walk down the board
                if not _hits(_tx,_ty): break
                _ty-=4.0
    o.append(f'<text x="{_tx:g}" y="{_ty:g}" size="{_tsz}" layer="21">{title}</text>')
    for (hx,hy,hd) in (holes or []):                      # board mounting holes (mechanical, non-plated)
        o.append(f'<hole x="{hx:.2f}" y="{hy:.2f}" drill="{hd}"/>')
    o.append('</plain>')
    o+=lib_xml([p[0] for p in parts.values()],True)
    o.append('<attributes></attributes><variantdefs></variantdefs>')   # std Eagle board sections
    o.append('<classes><class number="0" name="default" width="0" drill="0"/></classes>')
    o.append('<designrules name="default"><param name="layerSetup" value="(1*2*15*16)"/></designrules>')
    o.append('<elements>')
    # unplaced: park every part in a tidy column to the RIGHT of the board so
    # nothing sits on the outline; the ratsnest then guides manual placement.
    offx = W+25.4 if unplaced else 0.0
    for ref,pv in parts.items():
        dev,val,x,y=pv[:4]; rot=f' rot="{pv[4]}"' if len(pv)>4 else ""
        _off = 0.0 if (placed and ref in placed) else offx   # `placed` refs stay on the board
        ex,ey=x+_off,y
        # Smashed element with explicit NAME (tNames/25) + VALUE (tValues/27)
        # attributes — exactly how Eagle writes boards, so Fusion reliably shows
        # the refdes + part number instead of remapping them to scratch layers.
        # Silkscreen text goes OUTSIDE the footprint: NAME just above the pad
        # bounding box, VALUE just below it, both left-aligned to the box. These
        # used to sit at origin +/- 2.54 regardless of part size, which landed the
        # text ON the footprint for anything bigger than a 2-pin part — the 96-pin
        # DIN connector had "J1"/"SLOT1" across its pads, and the caps had their
        # values on top of them. (Not rotation-aware; nothing rotates today.)
        _pw,_ph,_pox,_poy = body_box(DEV[dev]["pkg"])
        _tx = ex+_pox                       # left-align with the body
        _ty_name = ey+_poy+_ph+SILK_GAP     # clear above the top edge
        _ty_val  = ey+_poy-SILK_GAP-1.778   # text top clear below the bottom edge
        # A part hard against the bottom edge (the backplane's R1/LED1 sit at
        # y=3.0) would push its value off the board, where it simply doesn't get
        # printed. Stack it above the name instead. Moving the part is not an
        # option -- the LED_A routing is pinned to it -- and this is silk only.
        if not unplaced and _ty_val < 0.5:
            _ty_val = _ty_name+1.778+0.6
        o.append(f'<element name="{ref}" library="p8x" package="{DEV[dev]["pkg"]}" value="{val}" x="{ex:.2f}" y="{ey:.2f}"{rot} smashed="yes">')
        _dn=' display="off"' if ref in hide_name else ""
        _dv=' display="off"' if ref in hide_val else ""
        o.append(f'<attribute name="NAME" x="{_tx:.2f}" y="{_ty_name:.2f}" size="1.778" layer="25" ratio="10"{_dn}/>')
        o.append(f'<attribute name="VALUE" x="{_tx:.2f}" y="{_ty_val:.2f}" size="1.778" layer="27" ratio="10"{_dv}/>')
        o.append('</element>')
    o.append('</elements><signals>')
    allnets=set(nets)|set(wires)|set(polys)
    for nn in sorted(allnets):
        o.append(f'<signal name="{nn}">')
        for ref,pin in nets.get(nn,[]):
            pad=DEV[parts[ref][0]]["pm"][pin]
            o.append(f'<contactref element="{ref}" pad="{pad}"/>')
        if unplaced: o.append('</signal>'); continue   # ratsnest only — no copper/pours
        for (x1,y1,x2,y2,ly,wd) in wires.get(nn,[]):
            o.append(f'<wire x1="{x1:.2f}" y1="{y1:.2f}" x2="{x2:.2f}" y2="{y2:.2f}" width="{wd}" layer="{ly}"/>')
        for (vx,vy) in vias.get(nn,[]):
            o.append(f'<via x="{vx:.2f}" y="{vy:.2f}" extent="1-16" drill="0.4" diameter="0.8"/>')
        for (ly,) in polys.get(nn,[]):
            o.append(f'<polygon width="0.254" layer="{ly}" isolate="0.3" rank="1">')
            for (vx,vy) in [(0,0),(W,0),(W,H),(0,H)]:
                o.append(f'<vertex x="{vx}" y="{vy}"/>')
            o.append('</polygon>')
        o.append('</signal>')
    o.append('</signals></board></drawing></eagle>')
    os.makedirs(os.path.dirname(fn) or ".",exist_ok=True)
    open(fn,"w").write("\n".join(o)+"\n")

def validate(fn,parts,nets):
    import xml.etree.ElementTree as ET
    t=ET.parse(fn); root=t.getroot(); errs=0
    if root.find(".//schematic") is not None:
        for pr in root.findall(".//pinref"):
            dev=parts[pr.get("part")][0]
            if pr.get("pin") not in DEV[dev]["L"]+DEV[dev]["R"]: errs+=1; print("bad pin",pr.get("part"),pr.get("pin"))
    else:
        for cr in root.findall(".//contactref"):
            dev=parts[cr.get("element")][0]
            pads={p[0] for p in PKG[DEV[dev]["pkg"]]}
            if cr.get("pad") not in pads: errs+=1; print("bad pad",cr.get("element"),cr.get("pad"))
        # footprint overlap guard (board only): rotation-aware AABBs over the pads
        def _rot(px,py,r): return {"R90":(-py,px),"R180":(-px,-py),"R270":(py,-px)}.get(r,(px,py))
        bxs=[]
        for ref,pv in parts.items():
            ps=PKG[DEV[pv[0]]["pkg"]]; d=max(p[4] for p in ps); rt=pv[4] if len(pv)>4 else "R0"
            xs=[];ys=[]
            for (_n,px,py,_dr,_di) in ps:
                rx,ry=_rot(px,py,rt); xs.append(pv[2]+rx); ys.append(pv[3]+ry)
            bxs.append((ref,min(xs)-d/2,min(ys)-d/2,max(xs)+d/2,max(ys)+d/2))
        ov=0
        for i in range(len(bxs)):
            for j in range(i+1,len(bxs)):
                a,b=bxs[i],bxs[j]
                if a[1]<b[3]-0.05 and b[1]<a[3]-0.05 and a[2]<b[4]-0.05 and b[2]<a[4]-0.05:
                    ov+=1
                    if ov<=3: print("  overlap:",a[0],"<->",b[0])
        if ov: print("  WARNING: %d footprint overlap(s) in %s — fix placement"%(ov,fn))
    seen=set()
    for nn,pins in nets.items():
        for rp in pins:
            assert rp not in seen,(rp,nn); seen.add(rp)
    print(fn,"validated, errors:",errs); assert errs==0

# ===================== CARD BUILDER ============================================
CARDS={}  # name -> (title, parts, nets) — used by render_traditional_auto.py
# name -> refs marked "DNP" in the card's source value (and each such IC's own
# 100 nF decoupling cap). card() turns an IC's value into its part number, which
# drops the marker, so gen_bom.py reads the DNP parts from here. Data only: no
# generated file depends on it.
DNP={}

# device -> orderable generic part number (the Eagle `value`). For these
# deterministic devices card() sets the value automatically and turns the part's
# original tuple text into its function label. Devices NOT listed (gate arrays,
# memory size variants, oscillators, passives, connectors) keep their tuple value.
PN={"74161":"74HCT161","74169":"74HCT169","74374":"74HCT374","74377V2":"74HCT377",
 "74151":"74HCT151","74139":"74HCT139","74138":"74HCT138","74157":"74HCT157",
 "74257":"74HCT257","74244":"74HCT244","74245":"74HCT245","7402":"74HCT02",
 "7410":"74HCT10","7430":"74HCT30","7474":"74HCT74","74181":"74HCT181",
 "74182":"74HCT182","74260":"74HCT260","28C64":"28C64","6850":"6850",
 "MAX232":"MAX232","DS1302":"DS1302","74175":"74HCT175","74688":"74HCT688",
 "ATMEGA1284":"ATmega1284P"}

# Recognized LED color suffixes. A LED value written "FUNC-COLOR" is split into
# value=COLOR, label=FUNC — but ONLY when the trailing token is one of these, so
# a hyphenated function name (5V-OK, -RES, USB-ACT) is not mistaken for a color.
LEDCOLORS={"GRN","RED","YEL","GREEN","YELLOW","BLU","BLUE","ORG","ORANGE",
           "WHT","WHITE","AMB","AMBER"}

def fp_box(pkg):
    """Footprint bounding box from the pad geometry: (w,h,ox,oy) where ox,oy is
    the bbox bottom-left relative to the part origin (pad dia included)."""
    pads=PKG[pkg]; xs=[p[1] for p in pads]; ys=[p[2] for p in pads]; d=max(p[4] for p in pads)
    return (max(xs)-min(xs)+d, max(ys)-min(ys)+d, min(xs)-d/2, min(ys)-d/2)

# Physical body outline (w,h,ox,oy in mm, same convention as fp_box) for packages
# whose moulded body is LARGER than their pad field. Silkscreen must clear the
# body, not the pads — text tucked just outside the pad box can still end up
# underneath plastic, where it is unreadable on the assembled board.
#
# Only the DIN 41612 connectors need this today. Their pad box measures 92.79mm
# tall, but that number is the M2.5 FIXING HOLES (at +/-45.0) plus pad diameter --
# the pin field itself is only 78.74mm (31 x 2.54). The real type-C body is
# 94.5mm long and ~12.5mm deep, so it overhangs the pad box on all four sides.
# That is exactly how "J1" and "SLOT1" ended up under the connector.
BODY={"FABC96S":(12.5,94.5,-6.25,-47.25),     # 96-way female, vertical (on backplane)
      "MABC96R":(12.5,94.5,-6.25,-47.25)}     # 96-way male, right-angle (on cards)

def body_box(pkg):
    """Outline the silkscreen must stay clear of: the physical body where we know
    it overhangs (BODY), else the pad bounding box."""
    return BODY.get(pkg) or fp_box(pkg)

# Gap between a part's body outline and its silkscreen text. 0.7mm was the bare
# minimum and left the labels visually crowded against the parts; 1.2mm reads
# clearly without pushing text into a neighbour.
SILK_GAP=1.2

def card(name,title,parts_ic,parts_small,nets,used_bus,labels=None,
         brd_outline_only=False,brd_unplaced=True,W=160,H=100,
         hide_name=None,hide_val=None,center_title=False,place=None,emit_files=True):
    """Build sch+brd for one plug-in card. `labels` maps ref -> logical-function
    text placed near the part on the schematic (the part's `value` is its part
    number). `brd_outline_only` emits a .brd with just the board dimensions;
    `brd_unplaced` emits all parts + ratsnest parked off the board (no routing).

    W,H are the board outline in mm. The default 160x100 is a standard Eurocard
    and EVERY board uses it — do not pass W/H unless the card genuinely needs the
    room. Note that J1 hugs the LEFT edge (x~0) with parts flowing +x, so extra W
    lands at the OUTER end (the end you can reach with the card seated).

    The bustest card used to pass W=200, scoped when it was ~45 parts. After the
    part-count cuts it is 27 parts and auto-flow fits them in 160x100 at 31% area
    with 10mm of slack, so it went back to standard: 200mm cantilevered off the
    DIN connector was a mechanical liability on the card that gets handled most."""
    for pin in ALLPINS:
        net=busnet(pin)
        if net in ("VCC","GND") or net in used_bus:
            nets.setdefault(net,[]).append(("J1",pin))
    # one 100nF decoupling cap per IC (card standards sec.5), each across
    # VCC<->GND and placed next to its IC. Numbered Cn, continuing AFTER any
    # functional caps the card already declares, so the block never collides with
    # a hand-placed C1/C2 (io-card has C2-C5, control has C1).
    import re as _re
    _cbase=max([int(_re.match(r'C(\d+)$',r).group(1))
                for r in parts_small if _re.match(r'C\d+$',r)]+[0])
    decap={}
    icrefs=list(parts_ic)
    decap_ref=[]                                   # keep the assigned names for the placer
    for i,ref in enumerate(icrefs):
        c="C%d"%(_cbase+i+1)
        decap_ref.append(c)
        decap[c]=("CAP1","100nF")
        nets.setdefault("VCC",[]).append((c,"1"))
        nets.setdefault("GND",[]).append((c,"2"))
    # Every IC's dedicated supply pins must be members of the VCC/GND nets — a
    # copper pour only connects pads that belong to the net, so without this the
    # chips sit unpowered next to the rails. (The hand-built memory card does this
    # explicitly; this loop gives the card()-built boards the same.)
    for ref,(dev,_val) in parts_ic.items():
        pins=DEV[dev]["L"]+DEV[dev]["R"]
        for rail in ("VCC","GND"):
            if rail in pins and (ref,rail) not in nets.get(rail,[]):
                nets.setdefault(rail,[]).append((ref,rail))   # skip if already wired by hand
    dnp={r for r,(_d,v) in list(parts_ic.items())+list(parts_small.items()) if "DNP" in v.upper()}
    dnp|={decap_ref[i] for i,r in enumerate(icrefs) if r in dnp}
    DNP[name]=dnp
    parts={"J1":("DIN96C","MABC96R")}
    parts.update(parts_ic); parts.update(parts_small); parts.update(decap)
    # Resolve the value field to the orderable part number (PN map wins for the
    # deterministic devices), and turn the original per-part text into a function
    # label for those; an explicit `labels` entry always overrides.
    lab=dict(labels or {})
    for ref,(dev,raw) in list(parts.items()):
        if dev in PN:                                  # deterministic logic/memory
            val,fn = PN[dev], (raw if raw and raw!=PN[dev] else None)
        elif dev=="LED" and "-" in raw and raw.rsplit("-",1)[1] in LEDCOLORS:
            fn,val = raw.rsplit("-",1)                 # "FUNC-COLOR" -> value=color, label=FUNC
            # Only split when the suffix is an actual color. A function name may
            # itself contain a hyphen (5V-OK, -RES, USB-ACT) and must pass through
            # whole as the value; the bustest LEDs put the FUNCTION on the silk.
        elif dev=="HDR3": val,fn = "1x3", (raw if raw not in ("1x3","") else None)
        elif dev=="HDR4": val,fn = "1x4", (raw if raw not in ("1x4","") else None)
        elif dev=="SW2":  val,fn = "SPST", (raw or None)
        else:             val,fn = raw, None           # gates/passives/connectors keep their value
        parts[ref]=(dev,val)
        if fn and ref not in lab: lab[ref]=fn          # explicit labels always win
    sch={}; order=[r for r in parts if r!="J1"]
    # J1 is the CARD edge connector: DIN96C -> MABC96R (male right-angle), matching
    # the board. It used to bind deviceset DIN96 (FABC96S, the female VERTICAL
    # backplane socket) here in the schematic while the board used MABC96R — a
    # schematic/board footprint mismatch on every card. The backplane's own slots
    # (below) correctly stay DIN96/FABC96S; only the cards mate as male.
    sch["J1"]=("DIN96C",parts["J1"][1],0,38.10)
    for i,ref in enumerate(order):
        dev,val=parts[ref]
        sch[ref]=(dev,val,140+(i%4)*101.6,38.10-(i//4)*139.7)
    # Footprint-aware placement: J1 (the DIN96 edge connector) hugs the left
    # edge; everything else flows left-to-right in rows sized to each part's real
    # pad-extent + clearance, wrapping at the board width and stacking downward.
    # This guarantees NO OVERLAPS. Dense cards may run past the board outline
    # (they genuinely don't fit 160x100 at safe pitch) — arrange by hand when
    # routing; the placement-view PDF flags the overflow.
    BW,BH,EDGE,GAP=W,H,4.0,2.6
    brd={}
    j1dev=parts["J1"][0]                       # DIN96C (card edge connector, has mounting holes)
    j1pkg=DEV[j1dev]["pkg"]
    j1w,j1h,j1ox,j1oy=fp_box(j1pkg)
    brd["J1"]=(j1dev,parts["J1"][1],EDGE-j1ox,BH-EDGE-j1h-j1oy)
    flow=[]                                   # (ref,dev,val,pkg) in placement order
    for i,ref in enumerate(icrefs):           # each IC immediately followed by its cap
        dev,val=parts[ref]; flow.append((ref,dev,val,DEV[dev]["pkg"]))
        flow.append((decap_ref[i],"CAP1","100nF",DEV["CAP1"]["pkg"]))
    for ref in parts_small:
        dev,val=parts[ref]; flow.append((ref,dev,val,DEV[dev]["pkg"]))
    x0=EDGE+j1w+GAP*2; cx=x0; cyt=BH-EDGE; rowh=0.0
    for ref,dev,val,pkg in flow:
        w,h,ox,oy=fp_box(pkg)
        if cx+w>BW-EDGE and cx>x0:            # wrap to next row
            cx=x0; cyt-=rowh+GAP; rowh=0.0
        brd[ref]=(dev,val,cx-ox,cyt-h-oy)     # top-left of this part at (cx,cyt)
        cx+=w+GAP; rowh=max(rowh,h)
    # `place` pins specific refs to explicit (x,y) on the board (origin = pad
    # reference point); write_brd keeps these on-board while everything else parks
    # off to the right. Used to pre-lay the LED banks so they import already tidy.
    for ref,(px,py) in (place or {}).items():
        dev,val=parts[ref]; brd[ref]=(dev,val,px,py)
    # include J1 so CARDS is the full board (the BOM counts it; the schematic
    # renderer filters J1 by name). Without it the card edge connectors were
    # missing from the BOM.
    allp=dict(parts)   # resolved values (part numbers) for the BOM / renderer
    CARDS[name]=(title,allp,nets)
    base="%s/p8x-%s"%(name,name)   # each board in its own subdirectory
    if EMIT and emit_files:
        write_sch(base+".sch",title,sch,nets,lab)
        validate(base+".sch",sch,nets)
        write_brd(base+".brd",title,brd,nets,{},{"GND":[(2,)],"VCC":[(15,)]},W,H,
                  outline_only=brd_outline_only,unplaced=brd_unplaced,
                  hide_name=hide_name,hide_val=hide_val,center_title=center_title,
                  placed=set(place or []))
        if not brd_outline_only:
            validate(base+".brd",brd,nets)
            # There used to be a companion "-full.brd" here: the same parts and
            # netlist, but with the flow placement left ON the board instead of
            # parked off it, as a "starting layout". Dropped -- it was never any
            # use. The placer orders parts by dictionary order, not signal flow,
            # so U1 sat next to U2 because of its name; nothing it produced was
            # worth dragging into shape rather than placing from the ratsnest.
            # It also shipped its own silkscreen collisions, which read as real
            # defects in every audit. The flow placement itself is still computed
            # above -- it is what gives the parked parts a tidy, non-overlapping
            # order, and it is still how we answer "do these parts fit?".

def N(nets,n,*p): nets.setdefault(n,[]).extend(p)

# ===================== CONTROL / MICROCODE CARD ================================
n={}
ic={"U1":("74161","CLK DIV"),"U2":("HEX14","74HCT14"),"U3":("7474","74HCT74"),
 "U4":("GATES14","74HCT00"),"U5":("GATES14","74HCT08"),"U6":("GATES14","74HCT32"),
 "U7":("74377V2","INSTR REG"),"U8":("74138","DLD DEC"),"U9":("74151","COND MUX"),
 "U10":("28C64","UCODE ROM0"),"U11":("28C64","UCODE ROM1"),
 "U12":("28C64","UCODE ROM2"),"U13":("28C64","UCODE ROM3"),
 "U14":("74374","PIPE0"),"U15":("74374","PIPE1"),"U16":("74374","PIPE2"),
 "U17":("74374","PIPE3"),"U18":("74161","STEP CNT"),
 "U19":("GATES14","74HCT86"),   # rev C: N^V for signed-compare cond mux
 # rev C: interrupt-controller footprints, provisioned DNP (Do Not Populate).
 # Pads + the IRQ bus line exist so the controller can be built post-fab WITHOUT
 # a respin, but the bus-critical bits (the forcing-buffer OUTPUTS onto the data
 # bus, the service/enable sequencer, and the memory -RD suppression) are
 # deliberately NOT wired here — they must be designed with DRC/breadboard first.
 "U20":("74244","IRQ-FORCE DNP"),"U21":("7474","IRQ/IE FF DNP")}
sm={"X1":("OSC","4MHZ"),"JP1":("JMP2X3","CLKSEL"),
 "SWR":("SW2","RUN/HALT"),"SWS":("SW2","STEP"),"SWT":("SW2","RESET"),
 "R1":("RES","10K"),"R2":("RES","10K"),"R3":("RES","10K"),"C1":("CAP","1uF"),
 "RP1":("RES","1K"),"LED3":("LED","PWR-GRN"),
 "R4":("RES","1K"),"LED4":("LED","RUN-GRN"),
 "R5":("RES","1K"),"LED5":("LED","HALT-RED")}
# JP1 clock select (2x3, 2026-10-24): one shunt across a row picks the clock --
# 1-2 = 4 MHz, 3-4 = 2 MHz, 5-6 = 1 MHz; the even pins are all CLKRAW
N(n,"OSCO",("X1","OUT"),("JP1","1"),("U1","CLK"))
N(n,"DIVQA",("U1","QA"),("JP1","3")); N(n,"DIVQB",("U1","QB"),("JP1","5"))
N(n,"CLKRAW",("JP1","2"),("JP1","4"),("JP1","6"),("U3","1CLK"),("U3","2CLK"),("U5","1A"))
N(n,"VCC",("U1","ENP"),("U1","ENT"),("U1","!LOAD"),("U3","!1PRE"),("U3","!2PRE"),
  ("U18","ENP"),("U18","ENT"),("R1","1"),("R2","1"),("R3","1"),("X1","VCC"),
  ("U8","G1"),("RP1","1"),("R4","1"),("R5","1"),
  *[("U%d"%k,"!WE") for k in (10,11,12,13)])
N(n,"GND",("U1","A"),("U1","B"),("U1","C"),("U1","D"),("U18","A"),("U18","B"),
  ("U18","C"),("U18","D"),("U9","D0"),("U9","!G"),
  ("U8","!G2B"),("X1","GND"),("SWR","1"),("SWS","1"),("SWT","1"),("C1","2"),
  ("LED3","K"),("U5","3A"),("U5","3B"),("U5","4A"),("U5","4B"),
  ("U6","2A"),("U6","2B"),("U6","3A"),("U6","3B"),
  *[("U%d"%k,"!CE") for k in (10,11,12,13)],*[("U%d"%k,"!OE") for k in (10,11,12,13)],
  *[("U%d"%k,"!OC") for k in (14,15,16,17)])
N(n,"VCC",("U9","D1"))
N(n,"RUNSW",("SWR","2"),("R3","2"),("U5","2A"))
N(n,"HALT",("U2","1A"))
N(n,"HALTN",("U2","1Y"),("U5","2B"))
N(n,"RUND",("U5","2Y"),("U3","1D"))
N(n,"STEPRAW",("SWS","2"),("R2","2"),("U2","2A"))
N(n,"STEPN",("U2","2Y"),("U2","3A"))
N(n,"STEPP",("U2","3Y"),("U3","2D"),("U4","1B"))
N(n,"STEPQ",("U3","2Q"),("U4","1A"),("U6","1B"))
N(n,"STEPCLR",("U4","1Y"),("U3","!2CLR"))
N(n,"RUNQ",("U3","1Q"),("U6","1A"),("U4","3A"),("U4","3B"))
N(n,"RUNLK",("U4","3Y"),("LED4","K"),("U4","4A"),("U4","4B"))
N(n,"HALTK",("U4","4Y"),("LED5","K"))
N(n,"CLKEN",("U6","1Y"),("U5","1B"))
N(n,"CLK",("U5","1Y"),("U2","6A"),("U7","CLK"),("U18","CLK"))
N(n,"CLKB",("U2","6Y"),*[("U%d"%k,"CLK") for k in (14,15,16,17)])
N(n,"RSTRAW",("SWT","2"),("R1","2"),("C1","1"),("U2","4A"))
N(n,"RSTP",("U2","4Y"),("U2","5A"))
N(n,"-RES",("U2","5Y"),("U1","!CLR"),("U3","!1CLR"),("U18","!CLR"))
for i in range(8):
    N(n,"D%d"%i,("U7","D%d"%(i+1)))
    N(n,"IRQ%d"%i,("U7","Q%d"%(i+1)),*[("U%d"%k,"A%d"%i) for k in (10,11,12,13)])
for i,dn in enumerate(("DLD0","DLD1","DLD2")):
    N(n,dn,("U8",["A","B","C"][i]))
N(n,"DLD3",("U8","!G2A"))
N(n,"-IRLD",("U8","Y6"),("U7","!E"))
for i in range(4):
    N(n,"SQ%d"%i,("U18",["QA","QB","QC","QD"][i]),*[("U%d"%k,"A%d"%(8+i)) for k in (10,11,12,13)])
N(n,"CONDY",("U9","Y"),*[("U%d"%k,"A12") for k in (10,11,12,13)])
for f,d in (("FC","D2"),("FZ","D3"),("FN","D4"),("FV","D5")):
    N(n,f,("U9",d))
# rev C signed-compare conditions: NV = FN^FV (U19, 74HCT86) -> mux D6 (FCOND 6,
# signed LT); NVZ = NV | FZ (spare U6 OR gate 4) -> mux D7 (FCOND 7, signed LE).
N(n,"FN",("U19","1A")); N(n,"FV",("U19","1B")); N(n,"NV",("U19","1Y"))
N(n,"NV",("U9","D6"))
N(n,"NV",("U6","4A")); N(n,"FZ",("U6","4B")); N(n,"NVZ",("U6","4Y"))
N(n,"NVZ",("U9","D7"))
N(n,"GND",("U19","2A"),("U19","2B"),("U19","3A"),("U19","3B"),("U19","4A"),("U19","4B"))
# rev C interrupt-controller footprints (DNP): only the SAFE, populate-ready
# connections. The forcing buffer holds its outputs DISABLED (high-Z) and carries
# the fixed $08 pattern on its inputs; the IRQ bus line reaches the FF. The buffer
# OUTPUTS (Y1-8 onto the data bus), the service/enable sequencer, the EI/DI/RTI
# opcode decode, and the memory -RD suppression are intentionally NOT wired here.
N(n,"VCC",("U20","!G1"),("U20","!G2"))                 # outputs forced high-Z
N(n,"VCC",("U20","A4"))                                # $08 input pattern: bit3 high
N(n,"GND",("U20","A1"),("U20","A2"),("U20","A3"),
          ("U20","A5"),("U20","A6"),("U20","A7"),("U20","A8"))
N(n,"IRQ",("U21","1D"))                                # reserved IRQ line (B29) -> pending FF
N(n,"-RES",("U21","!1CLR"),("U21","!2CLR"))            # power-up reset (safe if populated)
N(n,"VCC",("U21","!1PRE"),("U21","!2PRE"))
N(n,"GND",("U21","1CLK"),("U21","2D"),("U21","2CLK"))  # inactive defaults
# rev B 32-bit control word -> pipeline latches U14..U17 (8 bits each).
# Word bit b is latch U[14 + b//8], output Q[(b%8)+1].
PIPE={14:["DOE0","DOE1","DOE2","DOE3","DLD0","DLD1","DLD2","DLD3"],
 15:["PSEL0","PSEL1","PSEL2","PINC","PDEC","ALUS0","ALUS1","ALUS2"],
 16:["ALUS3","ALUM","CIN","SH0","SH1","LDF","FCOND0","FCOND1"],
 17:["FCOND2","URST","HALT","LDZN","SHCIN","SETC","CLRC","BSEL"]}
for k,sigs in PIPE.items():
    for b,sig in enumerate(sigs):
        N(n,"P%dB%d"%(k,b),("U%d"%k,"D%d"%(b+1)),("U%d"%(k-4),"IO%d"%b))
        N(n,sig,("U%d"%k,"Q%d"%(b+1)))
for i,f in enumerate(("FCOND0","FCOND1","FCOND2")):
    N(n,f,("U9",["A","B","C"][i]))
N(n,"URST",("U4","2A"),("U4","2B"))
N(n,"-USTL",("U4","2Y"),("U18","!LOAD"))
N(n,"LEDP",("RP1","2"),("LED3","A"))
N(n,"LEDRN",("R4","2"),("LED4","A")); N(n,"LEDHL",("R5","2"),("LED5","A"))
card("control-card","P8X CONTROL/MICROCODE CARD REV B",ic,sm,n,
 {"D%d"%i for i in range(8)}|{"DOE%d"%i for i in range(4)}|{"DLD%d"%i for i in range(4)}|
 {"PSEL0","PSEL1","PSEL2","PINC","PDEC","ALUS0","ALUS1","ALUS2","ALUS3","ALUM","CIN","SH0","SH1",
  "LDF","CLK","CLKB","-RES","FC","FZ","FN","FV","LDZN","SHCIN","SETC","CLRC","BSEL","IRQ"},
 labels={"U19":"N^V XOR"})

# ===================== REGISTER BANK CARD =====================================
n={}; ic={}
for p in range(4):
    for s,nm in enumerate(("L0","L1","H0","H1")):
        ic["U%d"%(1+p*4+s)]=("74169","P%d %s"%(p,nm))
for k in range(8): ic["U%d"%(17+k)]=("74244","PTR SEL %d"%k)
ic.update({"U25":("74244","ADDR LO"),"U26":("74244","ADDR HI"),
 "U27":("74257","RDBK LO"),"U28":("74257","RDBK HI"),"U29":("74244","RDBK OUT"),
 "U30":("74138","DLD DEC"),"U31":("74138","DOE DEC"),"U32":("74139","LOAD DEC"),
 "U33":("74138","SEL DEC"),"U34":("7402","74HCT02"),"U35":("HEX14","74HCT14"),
 "U36":("74244","ZERO P0"),"U37":("GATES14","74HCT08"),"U38":("GATES14","74HCT08"),
 # rev D: PT (PSEL=4) and PT2 (PSEL=5) are both four 74169 counters now -- the
 # 16-bit ops PHW/PLW/LPW increment PT, and MOVW needs a second cursor PT2. U39
 # widens to a 3-bit 74138 count decoder (-CNT0..5, so PT/PT2 count too); U53
 # ORs the PT2 load strobes. (Rev B/C had PT as two 74377 load-only latches.)
 "U39":("74138","CNT DEC"),"U40":("GATES14","74HCT32"),
 "U41":("74169","PT L0"),"U42":("74169","PT L1"),
 "U43":("74169","PT H0"),"U44":("74169","PT H1"),
 "U45":("74169","PT2 L0"),"U46":("74169","PT2 L1"),
 "U47":("74169","PT2 H0"),"U48":("74169","PT2 H1"),
 "U49":("74244","PT SEL LO"),"U50":("74244","PT SEL HI"),
 "U51":("74244","PT2 SEL LO"),"U52":("74244","PT2 SEL HI"),
 "U53":("GATES14","74HCT32")})
sm={"RP1":("RES","1K"),"LED3":("LED","PWR-GRN"),
 "R4":("RES","1K"),"LED4":("LED","RD-GRN"),"R5":("RES","1K"),"LED5":("LED","LD-YEL")}
for p in range(4):
    base=1+p*4
    for s in range(4):
        u="U%d"%(base+s)
        N(n,"CLK",(u,"CLK")); N(n,"UDB",(u,"UD")); N(n,"-CNT%d"%p,(u,"!ENP"))
        for bit in range(4):
            N(n,"D%d"%((s%2)*4+bit),(u,"ABCD"[bit]))
        N(n,("-LDL0E" if (p==0 and s<2) else "-LDH0E" if p==0 else
             "-LDL%d"%p if s<2 else "-LDH%d"%p),(u,"!LOAD"))
        if s==0: N(n,"GND",(u,"!ENT"))   # stage-0 !ENT tied low (standard 74169 cascade); -CNTp gates counting via !ENP, so it needn't jumper to pin 10 too
        else: N(n,"RC%d_%d"%(p,s-1),(u,"!ENT"))
        if s<3: N(n,"RC%d_%d"%(p,s),(u,"!RCO"))
        for bit in range(4):
            N(n,"PB%d"%(s*4+bit),)
        for bit,q in enumerate(("QA","QB","QC","QD")):
            N(n,"PQ%d_%d"%(p,s*4+bit),(u,q))
for p in range(4):
    for half in range(2):
        u="U%d"%(17+p*2+half)
        N(n,"-SEL%d"%p,(u,"!G1"),(u,"!G2"))
        for b in range(8):
            N(n,"PQ%d_%d"%(p,half*8+b),(u,"A%d"%(b+1)))
            N(n,"PB%d"%(half*8+b),(u,"Y%d"%(b+1)))
for half,u in ((0,"U25"),(1,"U26")):
    N(n,"GND",(u,"!G1"),(u,"!G2"))
    for b in range(8):
        N(n,"PB%d"%(half*8+b),(u,"A%d"%(b+1)))
        N(n,"A%d"%(half*8+b),(u,"Y%d"%(b+1)))
for k,(u,lo) in enumerate((("U27",0),("U28",4))):
    N(n,"POEHP",(u,"S")); N(n,"GND",(u,"!OE"))
    for b in range(4):
        N(n,"PB%d"%(lo+b),(u,"A%d"%(b+1)))
        N(n,"PB%d"%(8+lo+b),(u,"B%d"%(b+1)))
        N(n,"RB%d"%(lo+b),(u,"Y%d"%(b+1)))
N(n,"-POE",("U29","!G1"),("U29","!G2"))
for b in range(8):
    N(n,"RB%d"%b,("U29","A%d"%(b+1))); N(n,"D%d"%b,("U29","Y%d"%(b+1)))
for u,f in (("U30","DLD"),("U31","DOE")):
    for i,pn in enumerate(("A","B","C")): N(n,"%s%d"%(f,i),(u,pn))
    N(n,"%s3"%f,(u,"G1")); N(n,"GND",(u,"!G2A"),(u,"!G2B"))
# load-decode enables are gated with PSEL2 (off for PT); U40 also derives the
# PT load strobes. -LDLG/-LDHG = -LDL|PSEL2 / -LDH|PSEL2 ; -LDL4/-LDH4 = -LDL|-SEL4 etc.
N(n,"-LDL",("U30","Y0"),("U40","1A"),("U40","3A"))
N(n,"-LDH",("U30","Y1"),("U40","2A"),("U40","4A"))
N(n,"PSEL2",("U40","1B"),("U40","2B"))
N(n,"-SEL4",("U40","3B"),("U40","4B"))
N(n,"-LDLG",("U40","1Y"),("U32","!G1")); N(n,"-LDHG",("U40","2Y"),("U32","!G2"))
N(n,"-LDL4",("U40","3Y")); N(n,"-LDH4",("U40","4Y"))
# rev D: PT2 (PSEL=5) load strobes -- same OR pattern as PT's on U40.
# -LDL5 = -LDL | -SEL5 ; -LDH5 = -LDH | -SEL5 (active only when PT2 selected).
N(n,"-LDL",("U53","1A")); N(n,"-LDH",("U53","2A"))
N(n,"-SEL5",("U53","1B"),("U53","2B"))
N(n,"-LDL5",("U53","1Y")); N(n,"-LDH5",("U53","2Y"))
N(n,"GND",("U53","3A"),("U53","3B"),("U53","4A"),("U53","4B"))   # spare gates
N(n,"-POEL",("U31","Y0"),("U37","3A")); N(n,"-POEH",("U31","Y1"),("U37","3B"),("U35","2A"))
N(n,"POEHP",("U35","2Y"))
N(n,"-POE",("U37","3Y"),("U38","1A"),("U38","1B"))
# U32 load decoder (74139): PSEL0/1 on both gates -> -LDL0..3 / -LDH0..3
for i,pn in enumerate(("A1","B1","A2","B2")): N(n,"PSEL%d"%(i%2),("U32",pn))
for p in range(4):
    N(n,"-LDL%d"%p,("U32","1Y%d"%p)); N(n,"-LDH%d"%p,("U32","2Y%d"%p))
# U33 select decoder (74138, 3-bit PSEL): -SEL0..4 (P0-P3 + PT)
N(n,"PSEL0",("U33","A")); N(n,"PSEL1",("U33","B")); N(n,"PSEL2",("U33","C"))
N(n,"VCC",("U33","G1")); N(n,"GND",("U33","!G2A"),("U33","!G2B"))
for p in range(4): N(n,"-SEL%d"%p,("U33","Y%d"%p))
N(n,"-SEL4",("U33","Y4")); N(n,"-SEL5",("U33","Y5"))   # rev D: PSEL=5 = PT2
# U39 count decoder (74138, full 3-bit PSEL, enabled by CNTN low): -CNT0..5 so
# PT (PSEL=4) and PT2 (PSEL=5) count too (rev D). Y6/Y7 unused. This also removes
# the rev-B latency where PSEL>=4 aliased the 74139 gate onto -CNT0/-CNT1.
N(n,"PSEL0",("U39","A")); N(n,"PSEL1",("U39","B")); N(n,"PSEL2",("U39","C"))
N(n,"VCC",("U39","G1")); N(n,"GND",("U39","!G2B"))
N(n,"CNTN",("U34","1Y"),("U39","!G2A"))
for p in range(6): N(n,"-CNT%d"%p,("U39","Y%d"%p))
N(n,"PINC",("U34","1A")); N(n,"PDEC",("U34","1B"),("U35","1A"))
N(n,"UDB",("U35","1Y"))
N(n,"GND",*[("U34",p) for p in ("2A","2B","3A","3B","4A","4B")],
  *[("U35",p) for p in ("3A","4A","5A","6A")],
  ("U38","3A"),("U38","3B"),("U38","4A"),("U38","4B"),("LED3","K"),
  *[("U36","A%d"%k) for k in range(1,9)])
N(n,"-RES",("U36","!G1"),("U36","!G2"),("U37","1B"),("U37","2B"))
for b in range(8): N(n,"D%d"%b,("U36","Y%d"%(b+1)))
N(n,"-LDL0",("U37","1A")); N(n,"-LDL0E",("U37","1Y"))
N(n,"-LDH0",("U37","2A")); N(n,"-LDH0E",("U37","2Y"))
N(n,"-LDL",("U37","4A")); N(n,"-LDH",("U37","4B"))
N(n,"-LDP",("U37","4Y"),("U38","2A"),("U38","2B"))
N(n,"RDK",("U38","1Y"),("LED4","K")); N(n,"LDK",("U38","2Y"),("LED5","K"))
N(n,"VCC",("RP1","1"),("R4","1"),("R5","1"))
N(n,"LEDP",("RP1","2"),("LED3","A"))
N(n,"LEDRD",("R4","2"),("LED4","A")); N(n,"LEDLD",("R5","2"),("LED5","A"))
# PT (PSEL=4) and PT2 (PSEL=5) scratch pointers -- rev D. Both are now four
# 74169 counters each (identical structure to P0-P3, a carry chain on !RCO->!ENT)
# so the 16-bit ops can PINC them, loaded from D0-7 on -LDLp/-LDHp and driven
# onto the pointer bus PB via two 74244 select buffers gated by -SELp. Counter
# numbering: PT=U41-44, PT2=U45-48; select buffers PT=U49/50, PT2=U51/52.
for p in (4,5):
    base=41+(p-4)*4
    for s in range(4):
        u="U%d"%(base+s)
        N(n,"CLK",(u,"CLK")); N(n,"UDB",(u,"UD")); N(n,"-CNT%d"%p,(u,"!ENP"))
        for bit in range(4):
            N(n,"D%d"%((s%2)*4+bit),(u,"ABCD"[bit]))
        N(n,"-LDL%d"%p if s<2 else "-LDH%d"%p,(u,"!LOAD"))
        if s==0: N(n,"GND",(u,"!ENT"))   # stage-0 !ENT tied low (standard 74169 cascade); -CNTp gates counting via !ENP, so it needn't jumper to pin 10 too
        else: N(n,"RC%d_%d"%(p,s-1),(u,"!ENT"))
        if s<3: N(n,"RC%d_%d"%(p,s),(u,"!RCO"))
        for bit,q in enumerate(("QA","QB","QC","QD")):
            N(n,"PQ%d_%d"%(p,s*4+bit),(u,q))
    for half in range(2):
        u="U%d"%(49+(p-4)*2+half)
        N(n,"-SEL%d"%p,(u,"!G1"),(u,"!G2"))
        for b in range(8):
            N(n,"PQ%d_%d"%(p,half*8+b),(u,"A%d"%(b+1)))
            N(n,"PB%d"%(half*8+b),(u,"Y%d"%(b+1)))
n={k:v for k,v in n.items() if v}
card("regbank-card","P8X REGISTER BANK CARD REV D (P0=PC P3=SP, PT+PT2 scratch counters)",ic,sm,n,
 {"D%d"%i for i in range(8)}|{"A%d"%i for i in range(16)}|
 {"DLD%d"%i for i in range(4)}|{"DOE%d"%i for i in range(4)}|
 {"PSEL0","PSEL1","PSEL2","PINC","PDEC","CLK","-RES"})

# ===================== ALU CARD ===============================================
n={}
ic={"U1":("74377V2","A REG"),"U2":("74244","A OUT"),"U3":("74377V2","B REG"),
 "U4":("74244","B OUT"),"U5":("74377V2","T REG"),"U6":("74244","T OUT"),
 "U7":("74377V2","T2 REG"),"U8":("74244","T2 OUT"),
 "U9":("74181","ALU LO"),"U10":("74181","ALU HI"),"U11":("74182","CLA"),
 "U12":("74157","SH1 LO"),"U13":("74157","SH1 HI"),
 "U14":("74157","SH2 LO"),"U15":("74157","SH2 HI"),
 "U16":("74244","ALU OUT"),"U17":("74175","FLAGS"),"U18":("74260","Z DET"),
 "U19":("GATES14","74HCT08"),"U20":("74138","DOE DEC"),"U21":("74138","DLD DEC"),
 "U22":("74157","FLAG MUX"),"U23":("74244","FLAG OUT"),
 "U24":("GATES14","74HCT32"),"U25":("GATES14","74HCT00"),
 # rev B flag-register redesign (split C; LDZN Z/N; SETC/CLRC; carry-coupled shifter)
 "U26":("7474","C/V FLAG FF"),"U27":("74260","BUS Z-DET"),
 "U28":("74157","SHIFT-OUT MUX"),"U29":("74157","C-SRC MUX"),
 "U30":("74157","SHIN MUX"),"U31":("GATES14","74HCT08"),
 # rev C: 2nd ALU-input mux. B-side operand = B register (BSEL=0) or T (BSEL=1).
 "U32":("74157","B-MUX LO"),"U33":("74157","B-MUX HI"),
 # rev C: V (signed overflow) derivation — sign-bit method, ungated by M
 # (valid after ADD/SUB/CMP). U34 XORs, U35 ANDs.
 "U34":("GATES14","74HCT86"),"U35":("GATES14","74HCT08"),
 # 2026-11-27: RTI's flag restore (DLD=5 -> -LDFL on U21.Y5). U36 puts D0-D3 on
 # the four flag D inputs during -LDFL; U37.1 widens the flag clock enables.
 "U36":("74157","FLAG RESTORE"),"U37":("GATES14","74HCT00")}
sm={"RP1":("RES","1K"),"LED3":("LED","PWR-GRN"),
 "R4":("RES","1K"),"LED4":("LED","ALU-GRN"),"R5":("RES","1K"),"LED5":("LED","LDF-YEL")}
REGS=(("U1","U2","A","Y1"),("U3","U4","B","Y2"),("U5","U6","T","Y3"),("U7","U8","T2","Y4"))
for i,(ur,ub,nm,doey) in enumerate(REGS):
    N(n,"CLK",(ur,"CLK"))
    N(n,"-LD%s"%nm,(ur,"!E"),("U21","Y%d"%(i+1)))
    for b in range(8):
        N(n,"D%d"%b,(ur,"D%d"%(b+1)),(ub,"Y%d"%(b+1)))
        N(n,"%sQ%d"%(nm,b),(ur,"Q%d"%(b+1)),(ub,"A%d"%(b+1)))
    N(n,"-DOE%s"%nm,(ub,"!G1"),(ub,"!G2"),("U20",doey))
# A operand: A register straight to 74181 A inputs. B operand: routed through
# the rev-C B-mux (U32/U33, 74157) which selects B register (BSEL=0, on the A
# legs) or T register (BSEL=1, on the B legs); muxed result BMX -> 74181 B.
for b in range(4):
    N(n,"AQ%d"%b,("U9","A%d"%b)); N(n,"BMX%d"%b,("U9","B%d"%b))
    N(n,"AQ%d"%(4+b),("U10","A%d"%b)); N(n,"BMX%d"%(4+b),("U10","B%d"%b))
for mux,base in (("U32",0),("U33",4)):
    N(n,"BSEL",(mux,"S")); N(n,"GND",(mux,"!G"))
    for k in range(4):
        N(n,"BQ%d"%(base+k),(mux,"A%d"%(k+1)))   # BSEL=0 -> B register
        N(n,"TQ%d"%(base+k),(mux,"B%d"%(k+1)))   # BSEL=1 -> T register
        N(n,"BMX%d"%(base+k),(mux,"Y%d"%(k+1)))  # muxed operand -> 74181 B
for u in ("U9","U10"):
    for s in range(4): N(n,"ALUS%d"%s,(u,"S%d"%s))
    N(n,"ALUM",(u,"M"))
N(n,"CIN",("U9","CN"),("U11","CN"),("U30","A1"))   # ALU carry-in + shifter shift-in mux (A)
N(n,"CP0",("U9","!P"),("U11","!P0")); N(n,"CG0",("U9","!G"),("U11","!G0"))
N(n,"CP1",("U10","!P"),("U11","!P1")); N(n,"CG1",("U10","!G"),("U11","!G1"))
N(n,"CNX",("U11","CNX"),("U10","CN"))
N(n,"VCC",("U11","!P2"),("U11","!G2"),("U11","!P3"),("U11","!G3"))
# rev B: C flag is conventional active-high -> invert the raw 74181 Cn+4
# (active-low) with a spare U25 NAND gate before the flag mux.
N(n,"CFLG",("U10","CN4"),("U25","2A"),("U25","2B"))
N(n,"CFLGI",("U25","2Y"),("U29","A1"))   # inverted Cn+4 -> C-source mux (non-shift input)
for b in range(8):
    u="U12" if b<4 else "U13"; i=b%4+1
    N(n,"F%d"%b,("U9" if b<4 else "U10","F%d"%(b%4)),(u,"A%d"%i))
    if b>0: N(n,"F%d"%(b-1),(u,"B%d"%i))
for b in range(8):
    u="U14" if b<4 else "U15"; i=b%4+1
    N(n,"G%d"%b,("U12" if b<4 else "U13","Y%d"%(b%4+1)),(u,"A%d"%i))
    if b<7: N(n,"G%d"%(b+1),(u,"B%d"%i))
for b in range(8):
    N(n,"R%d"%b,("U14" if b<4 else "U15","Y%d"%(b%4+1)),("U16","A%d"%(b+1)))
    N(n,"D%d"%b,("U16","Y%d"%(b+1)))
for u in ("U12","U13"): N(n,"SH0",(u,"S")); N(n,"GND",(u,"!G"))
for u in ("U14","U15"): N(n,"SH1",(u,"S")); N(n,"GND",(u,"!G"))
N(n,"-DOEALU",("U16","!G1"),("U16","!G2"),("U20","Y5"),("U19","3A"),("U19","3B"))
for b in range(5): N(n,"R%d"%b,("U18",["A1","B1","C1","D1","E1"][b]))
for b in range(3): N(n,"R%d"%(5+b),("U18",["A2","B2","C2"][b]))
N(n,"GND",("U18","D2"),("U18","E2"))
N(n,"ZL",("U18","Y1"),("U19","1A")); N(n,"ZH",("U18","Y2"),("U19","1B"))
# ---- rev B flag register ----------------------------------------------------
# Z/N source mux U22 (74157, S=LDZN): A=ALU result flags, B=bus-derived (loads)
N(n,"ZFLG",("U19","1Y"),("U22","A1"))            # ALU zero (U18 -> U19 gate1)
N(n,"R7",("U22","A2"))                            # ALU result bit 7
N(n,"ZBUS",("U22","B1")); N(n,"D7",("U22","B2"))  # bus all-zero / bus bit 7
N(n,"LDZN",("U22","S")); N(n,"GND",("U22","!G"))
N(n,"ZSRC",("U22","Y1")); N(n,"NSRC",("U22","Y2"))
# bus zero-detect U27 (74260 dual 5-in NOR): ZBUS = NOR(D0-4) & NOR(D5-7)
for b in range(5): N(n,"D%d"%b,("U27",["A1","B1","C1","D1","E1"][b]))
for b in range(3): N(n,"D%d"%(5+b),("U27",["A2","B2","C2"][b]))
N(n,"GND",("U27","D2"),("U27","E2"))
N(n,"ZBL",("U27","Y1"),("U19","2A")); N(n,"ZBH",("U27","Y2"),("U19","2B"))
N(n,"ZBUS",("U19","2Y"))
# Z,N flip-flops in U17 (74175), clocked on (LDF|LDZN|LDFL); C and V in U26
# (7474), clocked on (LDF|LDFL). Their D inputs come through the restore mux U36 (74157, S=-LDFL): B = the normal
# sources (NC, ZSRC, NSRC, VSRC), A = D0-D3 while DLD=5 restores the flags
# (RTI; bit order C,Z,N,V = the DOE=6 flag byte). 2026-11-27: before this, DLD=5
# had no decoder output and no bus path into the flags at all.
N(n,"-LDFL",("U21","Y5"),("U36","S"),("U37","1B")); N(n,"GND",("U36","!G"))
for i,(src,dst) in enumerate((("NC","RC"),("ZSRC","RZ"),("NSRC","RN"),("VSRC","RV"))):
    N(n,"D%d"%i,("U36","A%d"%(i+1))); N(n,src,("U36","B%d"%(i+1))); N(n,dst,("U36","Y%d"%(i+1)))
N(n,"RZ",("U17","D1")); N(n,"RN",("U17","D2"))
# rev C: V (signed overflow). V = (A7^F7) & (A7^B7^~ALUS2). A7=AQ7, B7=BMX7
# (muxed B operand), F7=raw ALU result sign. U34 (74HCT86) XORs, U35 (74HCT08) AND.
N(n,"AQ7",("U34","1A"));   N(n,"F7",("U34","1B"));    N(n,"VX1",("U34","1Y"))   # A7^F7
N(n,"AQ7",("U34","2A"));   N(n,"BMX7",("U34","2B"));  N(n,"VX2",("U34","2Y"))   # A7^B7
N(n,"ALUS2",("U34","3A")); N(n,"VCC",("U34","3B"));   N(n,"NS2",("U34","3Y"))   # ~S2 = S2^1
N(n,"VX2",("U34","4A"));   N(n,"NS2",("U34","4B"));   N(n,"VX4",("U34","4Y"))   # A7^B7^~S2
N(n,"VX1",("U35","1A"));   N(n,"VX4",("U35","1B"));   N(n,"VSRC",("U35","1Y"))  # V = VX1 & VX4
N(n,"GND",("U35","2A"),("U35","2B"),("U35","3A"),("U35","3B"),("U35","4A"),("U35","4B"))
N(n,"-RES",("U17","!CLR"))
# C-flag source: shift-out when shifting else inverted Cn+4
N(n,"SH0",("U28","S")); N(n,"F0",("U28","A1")); N(n,"F7",("U28","B1"))
N(n,"SHOUT",("U28","Y1")); N(n,"GND",("U28","!G"))
N(n,"SH0",("U24","2A")); N(n,"SH1",("U24","2B")); N(n,"SHANY",("U24","2Y"))
N(n,"SHANY",("U29","S")); N(n,"SHOUT",("U29","B1"))   # CFLGI on A1 (wired above)
N(n,"NC",("U29","Y1")); N(n,"GND",("U29","!G"))
# C flag in its own 7474 (U26): clocked on LDF; SETC/CLRC force via preset/clear
N(n,"RC",("U26","1D")); N(n,"CLKFC",("U26","1CLK"))
N(n,"-SETCb",("U26","!1PRE")); N(n,"-CCLR",("U26","!1CLR"))
# V flag in U26's second half (2026-11-27): clocked with C on LDF|LDFL, so a load
# (LDZN) leaves V alone, as in the emulator and the FPGA. In U17 it was clocked on
# LDZN too and took VSRC, which is 0 in every LDZN word (ALU passes A).
N(n,"RV",("U26","2D")); N(n,"CLKFC",("U26","2CLK"))
N(n,"VCC",("U26","!2PRE")); N(n,"-RES",("U26","!2CLR"))
# shifter shift-in mux U30 (74157, S=SHCIN): CIN (A1) else current C (B1)
N(n,"SHCIN",("U30","S")); N(n,"FQC",("U30","B1"))
N(n,"SHIN",("U30","Y1"),("U12","B1"),("U15","B4")); N(n,"GND",("U30","!G"))
# clock gates (U31 AND) and flag forces (U24 OR / U25 NAND inverters)
N(n,"LDF",("U24","1A"),("U25","3A"),("U25","3B")); N(n,"LDZN",("U24","1B"))
N(n,"FENZN",("U24","1Y"),("U24","3A"))            # LDF | LDZN
N(n,"LDFK",("U37","1A"))                          # -LDF (U25.3, also the LDF LED)
N(n,"FENC",("U37","1Y"),("U31","1B"),("U24","3B")) # LDF | LDFL = NAND(-LDF,-LDFL)
N(n,"FENALL",("U24","3Y"),("U31","2A"))           # LDF | LDZN | LDFL
N(n,"GND",*[("U37",p) for p in ("2A","2B","3A","3B","4A","4B")])
N(n,"SETC",("U25","1A"),("U25","1B")); N(n,"-SETCb",("U25","1Y"))
N(n,"CLRC",("U25","4A"),("U25","4B")); N(n,"-CLRCb",("U25","4Y"))
N(n,"CLK",("U31","1A"),("U31","2B")); N(n,"CLKFC",("U31","1Y"))   # CLK & (LDF|LDFL)
N(n,"CLKFZN",("U31","2Y"),("U17","CLK"))          # CLK & (LDF|LDZN|LDFL)
N(n,"-RES",("U31","3A")); N(n,"-CLRCb",("U31","3B")); N(n,"-CCLR",("U31","3Y"))
N(n,"GND",("U31","4A"),("U31","4B"))
# flag outputs -> U23 buffer: FQC/FQV from U26, FQZ/FQN from U17
N(n,"FQC",("U26","1Q"),("U23","A1"),("U23","A5"))
N(n,"FQZ",("U17","Q1"),("U23","A2"),("U23","A6"))
N(n,"FQN",("U17","Q2"),("U23","A3"),("U23","A7"))
N(n,"FQV",("U26","2Q"),("U23","A4"),("U23","A8"))
for i in range(4): N(n,"D%d"%i,("U23","Y%d"%(i+1)))
for i,f in enumerate(("FC","FZ","FN","FV")): N(n,f,("U23","Y%d"%(i+5)))
N(n,"-DOEFLG",("U20","Y6"),("U23","!G1"))
N(n,"GND",("U23","!G2"))
for u,fld in (("U20","DOE"),("U21","DLD")):
    for i,pn in enumerate(("A","B","C")): N(n,"%s%d"%(fld,i),(u,pn))
    N(n,"%s3"%fld,(u,"!G2A")); N(n,"VCC",(u,"G1")); N(n,"GND",(u,"!G2B"))
N(n,"ALUK",("U19","3Y"),("LED4","K"))
N(n,"LDFK",("U25","3Y"),("LED5","K"))
N(n,"GND",("U19","4A"),("U19","4B"),("U24","4A"),("U24","4B"),("LED3","K"))
# spare inputs of U17/U22/U28/U29/U30 to GND: an HCT input must not float (2026-11-23)
N(n,"GND",("U17","D3"),("U17","D4"),*[("U22",p) for p in ("A3","B3","A4","B4")],
  *[(u,p) for u in ("U28","U29","U30") for p in ("A2","B2","A3","B3","A4","B4")])
N(n,"VCC",("RP1","1"),("R4","1"),("R5","1"))
N(n,"LEDP",("RP1","2"),("LED3","A"))
N(n,"LEDAL",("R4","2"),("LED4","A")); N(n,"LEDLF",("R5","2"),("LED5","A"))
card("alu-card","P8X ALU CARD REV B (conventional carry, LDZN, SETC/CLRC, carry-coupled shifter)",ic,sm,n,
 {"D%d"%i for i in range(8)}|{"DOE%d"%i for i in range(4)}|{"DLD%d"%i for i in range(4)}|
 {"ALUS0","ALUS1","ALUS2","ALUS3","ALUM","CIN","SH0","SH1","LDF","CLK","-RES",
  "FC","FZ","FN","FV","LDZN","SHCIN","SETC","CLRC","BSEL"},
 labels={"U31":"CLK/FORCE GATES","U34":"V XOR","U35":"V AND","U37":"FLAG CLK EN"})

# ===================== I/O CARD ===============================================
n={}
ic={"U1":("7430","IO PAGE"),"U2":("74138","PORT DEC"),"U3":("74138","DOE DEC"),
 "U4":("74138","DLD DEC"),"U5":("GATES14","74HCT32"),"U6":("GATES14","74HCT08"),
 "U7":("74161","BAUD DIV"),"U8":("MAX232","RS232"),"U9":("74244","SW IN"),
 "U10":("74374","LED PORT"),"U11":("74244","MON A-LO"),"U12":("74244","MON A-HI"),
 "U13":("74244","MON D"),"U14":("6850","ACIA1"),"U15":("GATES14","74HCT00"),
 "U16":("DS1302","RTC DNP"),                       # rev C: real-time clock, provisioned DNP
 "U17":("6850","ACIA2"),"U18":("HEX14","74HCT14")} # rev B: 2nd serial + its E-gate inverter
sm={"X2":("OSC","2.4576MHZ"),"SW1":("DIP8SW","INPUT"),"RNP":("SIP9","8X10K"),
 "RL1":("RNISO8D","8X330R"),"LA1":("LEDARR8","8-LED BAR"),
 "RM1":("RNISO8D","8X330R"),"LM1":("LEDARR8","A0-7"),
 "RM2":("RNISO8D","8X330R"),"LM2":("LEDARR8","A8-15"),
 "RM3":("RNISO8D","8X330R"),"LM3":("LEDARR8","D0-7"),
 "DB9A":("DSUB9F","SERIAL1"),"DB9B":("DSUB9F","SERIAL2"),      # rev B: two RS-232 DB9s
 "JP1":("JMP2X3","S1 SWAP"),"JP2":("JMP2X3","S2 SWAP"),        # RX/TX straight/null-modem
 "C2":("CAP","1uF"),"C3":("CAP","1uF"),"C4":("CAP","1uF"),
 "C5":("CAP","1uF"),"RP1":("RES","1K"),"LED3":("LED","PWR-GRN"),
 "R4":("RES","1K"),"LED4":("LED","IOSEL-YEL"),
 # rev C RTC support parts (DNP): 32.768kHz crystal, backup coin cell, and a
 # 3-pin header breaking out the DS1302 3-wire (CE/SCLK/IO). It is a bit-banged
 # 3-wire peripheral on J3, NOT memory-mapped -- $FF08 now belongs to ACIA2 (rev B).
 "X3":("XTAL32","32.768KHZ"),"BT1":("COIN","CR2032"),"J3":("HDR3","RTC 3-WIRE")}
for i in range(8): N(n,"A%d"%(8+i),("U1","ABCDEFGH"[i]))
N(n,"IOPG",("U1","Y"),("U2","!G2A"),("U15","3A"),("U15","3B"))
for i,pn in enumerate(("A","B","C")): N(n,"A%d"%(i+1),("U2",pn))
N(n,"VCC",("U2","G1")); N(n,"GND",("U2","!G2B"))
N(n,"-P0",("U2","Y0"),("U5","1A")); N(n,"-P1",("U2","Y1"),("U5","2A"))
N(n,"-P2",("U2","Y2"),("U15","2A"),("U15","2B"))
for u,fld,y in (("U3","DOE","-RD"),("U4","DLD","-MEMW")):
    for i,pn in enumerate(("A","B","C")): N(n,"%s%d"%(fld,i),(u,pn))
    N(n,"%s3"%fld,(u,"!G2A")); N(n,"VCC",(u,"G1")); N(n,"GND",(u,"!G2B"))
N(n,"-RD",("U3","Y7"),("U5","1B"),("U5","4A"))
N(n,"-MEMW",("U4","Y7"),("U5","2B"),("U5","4B"),("U14","RW"))
N(n,"-SWOE",("U5","1Y"),("U9","!G1"),("U9","!G2"))
N(n,"LW1",("U5","2Y"),("U5","3A"))
N(n,"CLKB",("U15","1A"),("U15","1B"),("U6","2B"))
N(n,"CLKBN",("U15","1Y"),("U5","3B"))
N(n,"LCK",("U5","3Y"),("U10","CLK"))
N(n,"BOEISH",("U5","4Y"),("U15","4A"),("U15","4B"))
N(n,"ACCP",("U15","4Y"),("U6","3B"))
N(n,"IOPGN",("U15","3Y"),("U6","3A"))
N(n,"SELP",("U6","3Y"),("R4","2"))
N(n,"LED4A",("R4","1"))
N(n,"LED4A",("LED4","A")); N(n,"GND",("LED4","K"))
N(n,"P2P",("U15","2Y"),("U6","2A"))
N(n,"EEN",("U6","2Y"),("U14","E"))
for b in range(8):
    N(n,"SWN%d"%b,("SW1","A%d"%(b+1)),("RNP","R%d"%(b+1)),("U9","A%d"%(b+1)))
    N(n,"GND",("SW1","B%d"%(b+1)))
    N(n,"D%d"%b,("U9","Y%d"%(b+1)),("U10","D%d"%(b+1)),("U13","A%d"%(b+1)),("U14","D%d"%b))
    N(n,"LP%d"%b,("U10","Q%d"%(b+1)),("RL1","A%d"%(b+1)))
    N(n,"LR%d"%b,("RL1","B%d"%(b+1)),("LA1","A%d"%(b+1)))
    N(n,"GND",("LA1","K%d"%(b+1)))
N(n,"VCC",("RNP","COM"),("U14","CS0"),("U14","CS1"))
N(n,"GND",("U10","!OC"),("U14","!CTS"),("U14","!DCD"))
N(n,"-P2",("U14","!CS2"))
N(n,"A0",("U14","RS"))
N(n,"BOSC",("X2","OUT"),("U7","CLK"))
N(n,"VCC",("X2","VCC"),("U7","ENP"),("U7","ENT"),("U7","!LOAD"),("U7","!CLR"))
N(n,"GND",("X2","GND"),("U7","A"),("U7","B"),("U7","C"),("U7","D"))
N(n,"BCLK",("U7","QD"),("U14","TXCLK"),("U14","RXCLK"))
N(n,"TXD",("U14","TXD"),("U8","T1IN"))
N(n,"RXD",("U14","RXD"),("U8","R1OUT"))
# ACIA1 RS-232 through the RX/TX swap jumper JP1 to DB9-A. Center pins 3/4 = the
# MAX232 side (SOUT/SIN); pins 1/6 = DB9.3 (TXD), pins 2/5 = DB9.2 (RXD). A pair of
# shunts selects straight-through (DTE) or crossed (null-modem).
N(n,"SOUT",("U8","T1OUT"),("JP1","3")); N(n,"SIN",("U8","R1IN"),("JP1","4"))
N(n,"S1TXD",("JP1","1"),("JP1","6"),("DB9A","3")); N(n,"S1RXD",("JP1","2"),("JP1","5"),("DB9A","2"))
N(n,"GND",("DB9A","5"),("LED3","K"))
N(n,"C1PN",("U8","C1P"),("C2","1")); N(n,"C1MN",("U8","C1M"),("C2","2"))
N(n,"C2PN",("U8","C2P"),("C3","1")); N(n,"C2MN",("U8","C2M"),("C3","2"))
N(n,"VPN",("U8","VP"),("C4","1")); N(n,"GND",("C4","2"))
N(n,"VMN",("U8","VM"),("C5","1")); N(n,"GND",("C5","2"))
# ---- 2nd serial channel: ACIA2 ($FF08/09) on MAX232 chan 2 -> DB9-B via JP2 ----
# -P4 = U2.Y4 ($FF08). E2 = P4P AND CLKB (mirrors ACIA1's EEN); P4P = inverted -P4
# via U18 (HEX inverter). One MAX232 (U8) serves BOTH channels: T1/R1 = ACIA1,
# T2/R2 = ACIA2. This is the parked peripheral card's 2nd-serial design, brought
# onto the standalone io-card.
N(n,"-P4",("U2","Y4"),("U18","1A")); N(n,"P4P",("U18","1Y"),("U6","4A"))
N(n,"CLKB",("U6","4B")); N(n,"E2",("U6","4Y"),("U17","E"))
for b in range(8): N(n,"D%d"%b,("U17","D%d"%b))
N(n,"VCC",("U17","CS0"),("U17","CS1")); N(n,"-P4",("U17","!CS2"))
N(n,"A0",("U17","RS")); N(n,"-MEMW",("U17","RW"))
N(n,"BCLK",("U17","TXCLK"),("U17","RXCLK"))
N(n,"GND",("U17","!CTS"),("U17","!DCD"))
N(n,"TXD2",("U17","TXD"),("U8","T2IN")); N(n,"RXD2",("U17","RXD"),("U8","R2OUT"))
N(n,"SOUT2",("U8","T2OUT"),("JP2","3")); N(n,"SIN2",("U8","R2IN"),("JP2","4"))
N(n,"S2TXD",("JP2","1"),("JP2","6"),("DB9B","3")); N(n,"S2RXD",("JP2","2"),("JP2","5"),("DB9B","2"))
N(n,"GND",("DB9B","5"))
N(n,"GND",("U18","2A"),("U18","3A"),("U18","4A"),("U18","5A"),("U18","6A"))  # unused inverters
for half,u in ((0,"U11"),(1,"U12")):
    N(n,"GND",(u,"!G1"),(u,"!G2"))
    for b in range(8):
        N(n,"A%d"%(half*8+b),(u,"A%d"%(b+1)))
        N(n,"MA%d"%(half*8+b),(u,"Y%d"%(b+1)))
N(n,"GND",("U13","!G1"),("U13","!G2"))
for b in range(8): N(n,"MD%d"%b,("U13","Y%d"%(b+1)))
for arr,(rm,lm,pre) in enumerate((("RM1","LM1","MA"),("RM2","LM2","MA"),("RM3","LM3","MD"))):
    off=8 if arr==1 else 0
    for b in range(8):
        sig="%s%d"%(pre,off+b)
        N(n,sig,(rm,"A%d"%(b+1)))
        N(n,"ML%d_%d"%(arr,b),(rm,"B%d"%(b+1)),(lm,"A%d"%(b+1)))
        N(n,"GND",(lm,"K%d"%(b+1)))
N(n,"VCC",("RP1","1"))
N(n,"LEDP",("RP1","2"),("LED3","A"))
N(n,"GND",("U6","1A"),("U6","1B"))
# rev C RTC (DS1302) — fully isolated 3-wire peripheral, safe to wire (no bus
# contention possible). Crystal across X1/X2, VCC1 from +5, VCC2 from the coin
# cell, and the 3-wire (CE/SCLK/IO) brought to header J3. Connecting the 3-wire
# to a CPU port (reserved $FF08) is left for bring-up — jumper J3 to spare port
# bits, or add a small DNP latch/buffer once the protocol is validated.
N(n,"RTCX1",("U16","X1"),("X3","1")); N(n,"RTCX2",("U16","X2"),("X3","2"))
N(n,"VCC",("U16","VCC1")); N(n,"VBAT",("U16","VCC2"),("BT1","+"))
N(n,"GND",("U16","GND"),("BT1","-"))
N(n,"RTCCE",("U16","CE"),("J3","1")); N(n,"RTCSCLK",("U16","SCLK"),("J3","2"))
N(n,"RTCIO",("U16","IO"),("J3","3"))
card("io-card","P8X I/O CARD REV B - 2x ACIA/DB9 + SWITCHES + LEDS + BUS MONITOR",ic,sm,n,
 {"D%d"%i for i in range(8)}|{"A%d"%i for i in range(16)}|
 {"DOE%d"%i for i in range(4)}|{"DLD%d"%i for i in range(4)}|{"CLKB","-RES"})

# ===================== CF-IDE CARD ============================================
n={}
ic={"U1":("74245","DATA BUF 0"),"U2":("7430","IO PAGE"),"U3":("74138","DOE DEC"),
 "U4":("74138","DLD DEC"),"U5":("HEX14","74HCT14"),"U6":("7410","74HCT10"),
 "U7":("7410","74HCT10"),"U8":("GATES14","74HCT08"),
 # rev C: 8-bit-mode fallback latch (DNP). Only needed if a CF card refuses True
 # IDE 8-bit mode; it captures the CF high data byte (D8-15) so it can be read
 # back separately. Provisioned DNP — inputs wired, outputs/clock/decode deferred.
 "U9":("74374","CF HI-BYTE DNP"),
 # rev B: a SECOND fully-decoded CF drive at $FF18-1F (drive 1). Its own data
 # buffer (U10) + strobe glue (U11) + header J5, so two CF-IDE adapters plug in as
 # two independent masters -- no unreliable True-IDE master/slave. The OS already
 # supports /d1 (dual-volume), but the firmware and emulator still select drive 1
 # with the ATA device bit on $FF10-17; CFSETL/CFINIT need a drive-selectable port
 # base before drive 1 on this card works (BACKLOG NEXT).
 "U10":("74245","DATA BUF 1"),"U11":("7410","74HCT10")}
sm={"J2":("IDE40","IDE-40 D0"),"J5":("IDE40","IDE-40 D1"),
 "RN1":("SIP9","8X10K"),"RN3":("SIP9","8X10K"),
 "RP1":("RES","1K"),"LED3":("LED","PWR-GRN"),
 "R4":("RES","1K"),"LED4":("LED","ACT0-YEL"),
 "R5":("RES","330R"),"LED5":("LED","DASP-GRN"),
 "R6":("RES","1K"),"LED6":("LED","ACT1-YEL")}
for i in range(8): N(n,"A%d"%(8+i),("U2","ABCDEFGH"[i]))
N(n,"IOPG",("U2","Y"),("U5","1A"))
N(n,"IOPGP",("U5","1Y"),("U6","1A"),("U6","2A"))
for u,fld,y in (("U3","DOE","-RD"),("U4","DLD","-MEMW")):
    for i,pn in enumerate(("A","B","C")): N(n,"%s%d"%(fld,i),(u,pn))
    N(n,"%s3"%fld,(u,"!G2A")); N(n,"VCC",(u,"G1")); N(n,"GND",(u,"!G2B"))
N(n,"-RD",("U3","Y7"),("U5","2A")); N(n,"-MEMW",("U4","Y7"),("U5","3A"))
N(n,"RDP",("U5","2Y"),("U7","1B")); N(n,"WRP",("U5","3Y"),("U7","2B"))
N(n,"A3",("U6","2C"),("U5","4A")); N(n,"A3N",("U5","4Y"),("U6","1C"))
N(n,"A4",("U6","1B"),("U6","2B"))
# --- drive 0: command block $FF10-17 (CS0). Command-only now, so its old control
#     block J2.38 (CS1) is tied inactive; drive 1 takes over the $FF18-1F term. ---
N(n,"-CS0",("U6","1Y"),("J2","37"),("U5","5A"))   # -CFSEL0 = -CS0 straight to the SELP inverter
N(n,"VCC",("J2","38"))                            # drive-0 control CS1 unused (idle high)
N(n,"SELP",("U5","5Y"),("U7","1A"),("U7","2A"))   # SELP0 = NOT -CS0
N(n,"CLKB",("U7","1C"),("U7","2C"),("U11","1C"),("U11","2C"))
N(n,"-IOR",("U7","1Y"),("J2","25"),("U1","DIR"),("U8","2A"))
N(n,"-IOW",("U7","2Y"),("J2","23"),("U8","2B"))
N(n,"-CFOE",("U8","2Y"),("U1","!OE"),("U8","3A"),("U8","3B"))
N(n,"ACTK",("U8","3Y"),("LED4","K"))
# --- drive 1: command block $FF18-1F on its own header J5 (own buffer + strobes) -
N(n,"-CS1",("U6","2Y"),("J5","37"),("U5","6A"))   # -CS1 = page.A4.A3 -> drive-1 CS0 + inverter
N(n,"SELP1",("U5","6Y"),("U11","1A"),("U11","2A"))# SELP1 = NOT -CS1
N(n,"RDP",("U11","1B")); N(n,"WRP",("U11","2B"))  # reuse the shared read/write pulses
N(n,"-IOR1",("U11","1Y"),("J5","25"),("U10","DIR"),("U8","4A"))
N(n,"-IOW1",("U11","2Y"),("J5","23"),("U8","4B"))
N(n,"-CFOE1",("U8","4Y"),("U10","!OE"),("LED6","K"))  # drive-1 buffer OE + activity LED
N(n,"VCC",("J5","38"))                            # drive-1 control CS1 unused (idle high)
# per-drive data buffers (only the selected drive drives D0-7 on a read)
for b in range(8):
    N(n,"D%d"%b,("U1","A%d"%b),("U10","A%d"%b))
    N(n,"CFD%d"%b,("U1","B%d"%b),("J2",str(17-2*b)))
    N(n,"CF1D%d"%b,("U10","B%d"%b),("J5",str(17-2*b)))
# shared CPU->drive lines (address, reset) + per-drive open-drain status pull-ups
for i,pin in enumerate(("35","33","36")): N(n,"A%d"%i,("J2",pin),("J5",pin))
N(n,"-RES",("J2","1"),("J5","1"))
N(n,"VCC",("RN1","COM"),("J2","29"),("RN3","COM"),("J5","29"))
N(n,"IORDY",("RN1","R1"),("J2","27"));  N(n,"IORDY1",("RN3","R1"),("J5","27"))
N(n,"-PDIAG",("RN1","R2"),("J2","34")); N(n,"-PDIAG1",("RN3","R2"),("J5","34"))
N(n,"-DASP",("RN1","R3"),("J2","39"),("LED5","K")); N(n,"-DASP1",("RN3","R3"),("J5","39"))
N(n,"GND",("J2","28"),("J5","28"),
  *[("J2",p) for p in ("2","19","22","24","26","30","40")],
  *[("J5",p) for p in ("2","19","22","24","26","30","40")],
  ("LED3","K"),
  ("U6","3A"),("U6","3B"),("U6","3C"),("U7","3A"),("U7","3B"),("U7","3C"),
  ("U11","3A"),("U11","3B"),("U11","3C"),          # U11 spare gate tied off
  ("U8","1A"),("U8","1B"))                          # U8 gate 1 freed (old -CFSEL) -> tie off
N(n,"VCC",("RP1","1"),("R4","1"),("R5","1"),("R6","1"))
N(n,"LEDP",("RP1","2"),("LED3","A"))
N(n,"LEDAC",("R4","2"),("LED4","A")); N(n,"LEDDA",("R5","2"),("LED5","A"))
N(n,"LEDAC1",("R6","2"),("LED6","A"))
# rev C 8-bit fallback latch (DNP). Capture the CF high data byte D8-15 (J2 even
# data pins) into U9; safe wiring only: inputs from the CF connector, output
# enable held high (high-Z) and clock grounded (never latches). The bus-critical
# parts — Q outputs onto D0-7 and a decoded read/clock — are deferred (design
# with DRC). Only populate if 8-bit-mode testing shows a card needs it.
for b,pin in enumerate(("4","6","8","10","12","14","16","18")):
    N(n,"CFD%d"%(8+b),("U9","D%d"%(b+1)),("J2",pin))
N(n,"VCC",("U9","!OC")); N(n,"GND",("U9","CLK"))   # outputs high-Z, no clocking (safe)
card("cf-card","P8X CF-IDE CARD REV B - 2x 8-BIT TRUE IDE ($FF10 + $FF18)",ic,sm,n,
 {"D%d"%i for i in range(8)}|{"A0","A1","A2","A3","A4"}|{"A%d"%i for i in range(8,16)}|
 {"DOE%d"%i for i in range(4)}|{"DLD%d"%i for i in range(4)}|{"CLKB","-RES"})

# ===================== PERIPHERAL CARD (I/O + CF-IDE [+ PS/2]) ================
# The combined card that supersedes io-card + cf-card (+ the PS/2 design). It
# SHARES one front-end decode -- a single 7430 I/O-page detector (U1) plus one
# DOE->-RD (U2) and one DLD->-MEMW (U3) 74138 feed BOTH the I/O and CF sections,
# dropping the three duplicate decoders each standalone card carried. Addresses
# are unchanged ($FF00-09 I/O, $FF10-17 CF), so NO software/emulator change.
# STAGE 1 = the I/O+CF merge below. STAGE 2 (a 2nd 6850+DB9 serial and the
# ATmega328 PS/2 latch-bridge) is added later. emit_files=False -> feeds the
# KiCad flow only (the Eagle boards stay frozen); placement is bespoke (KiCad).
pcn={}
# ---- shared front-end decode ------------------------------------------------
pcic={"U1":("7430","IO PAGE"),"U2":("74138","DOE DEC"),"U3":("74138","DLD DEC")}
for i in range(8): N(pcn,"A%d"%(8+i),("U1","ABCDEFGH"[i]))
N(pcn,"IOPG",("U1","Y"))
for u,fld in (("U2","DOE"),("U3","DLD")):
    for i,pn in enumerate(("A","B","C")): N(pcn,"%s%d"%(fld,i),(u,pn))
    N(pcn,"%s3"%fld,(u,"!G2A")); N(pcn,"VCC",(u,"G1")); N(pcn,"GND",(u,"!G2B"))
N(pcn,"-RD",("U2","Y7")); N(pcn,"-MEMW",("U3","Y7"))
# ---- I/O section (from io-card; its 7430+2x138 decode is now the shared set) --
pcic.update({"U4":("74138","PORT DEC"),"U5":("GATES14","74HCT32"),"U6":("GATES14","74HCT08"),
 "U7":("74161","BAUD DIV"),"U8":("MAX232","RS232"),"U9":("74244","SW IN"),
 "U10":("74374","LED PORT"),"U11":("74244","MON A-LO"),"U12":("74244","MON A-HI"),
 "U13":("74244","MON D"),"U14":("6850","ACIA1"),"U15":("GATES14","74HCT00"),
 "U16":("DS1302","RTC DNP")})
N(pcn,"IOPG",("U4","!G2A"),("U15","3A"),("U15","3B"))
for i,pn in enumerate(("A","B","C")): N(pcn,"A%d"%(i+1),("U4",pn))
N(pcn,"VCC",("U4","G1")); N(pcn,"GND",("U4","!G2B"))
N(pcn,"-P0",("U4","Y0"),("U5","1A")); N(pcn,"-P1",("U4","Y1"),("U5","2A"))
N(pcn,"-P2",("U4","Y2"),("U15","2A"),("U15","2B"))
N(pcn,"-RD",("U5","1B"),("U5","4A"))
N(pcn,"-MEMW",("U5","2B"),("U5","4B"),("U14","RW"))
N(pcn,"-SWOE",("U5","1Y"),("U9","!G1"),("U9","!G2"))
N(pcn,"LW1",("U5","2Y"),("U5","3A"))
N(pcn,"CLKB",("U15","1A"),("U15","1B"),("U6","2B"))
N(pcn,"CLKBN",("U15","1Y"),("U5","3B"))
N(pcn,"LCK",("U5","3Y"),("U10","CLK"))
N(pcn,"BOEISH",("U5","4Y"),("U15","4A"),("U15","4B"))
N(pcn,"ACCP",("U15","4Y"),("U6","3B"))
N(pcn,"IOPGN",("U15","3Y"),("U6","3A"))
N(pcn,"SELP",("U6","3Y"),("R4","2"))
N(pcn,"LED4A",("R4","1"),("LED4","A")); N(pcn,"GND",("LED4","K"))
N(pcn,"P2P",("U15","2Y"),("U6","2A"))
N(pcn,"EEN",("U6","2Y"),("U14","E"))
for b in range(8):
    N(pcn,"SWN%d"%b,("SW1","A%d"%(b+1)),("RNP","R%d"%(b+1)),("U9","A%d"%(b+1)))
    N(pcn,"GND",("SW1","B%d"%(b+1)))
    N(pcn,"D%d"%b,("U9","Y%d"%(b+1)),("U10","D%d"%(b+1)),("U13","A%d"%(b+1)),("U14","D%d"%b))
    N(pcn,"LP%d"%b,("U10","Q%d"%(b+1)),("RL1","A%d"%(b+1)))
    N(pcn,"LR%d"%b,("RL1","B%d"%(b+1)),("LA1","A%d"%(b+1)))
    N(pcn,"GND",("LA1","K%d"%(b+1)))
N(pcn,"VCC",("RNP","COM"),("U14","CS0"),("U14","CS1"))
N(pcn,"GND",("U10","!OC"),("U14","!CTS"),("U14","!DCD"))
N(pcn,"-P2",("U14","!CS2"))
N(pcn,"A0",("U14","RS"))
N(pcn,"BOSC",("X2","OUT"),("U7","CLK"))
N(pcn,"VCC",("X2","VCC"),("U7","ENP"),("U7","ENT"),("U7","!LOAD"),("U7","!CLR"))
N(pcn,"GND",("X2","GND"),("U7","A"),("U7","B"),("U7","C"),("U7","D"))
N(pcn,"BCLK",("U7","QD"),("U14","TXCLK"),("U14","RXCLK"))
N(pcn,"TXD",("U14","TXD"),("U8","T1IN"))
N(pcn,"RXD",("U14","RXD"),("U8","R1OUT"))
# serial 1 (ACIA1) RS-232 through the RX/TX swap jumper JP1 to DB9-A. On JP1
# (2x3): centre row = P8X TX(3)/RX(4); TOP jumpers (1-3,2-4)=STRAIGHT, BOTTOM
# jumpers (3-5,4-6)=NULL. DB9 pin3=TXD, pin2=RXD (both wired to two JP pins).
N(pcn,"SOUT",("U8","T1OUT"),("JP1","3")); N(pcn,"SIN",("U8","R1IN"),("JP1","4"))
N(pcn,"S1TXD",("JP1","1"),("JP1","6"),("DB9A","3"))
N(pcn,"S1RXD",("JP1","2"),("JP1","5"),("DB9A","2"))
N(pcn,"GND",("DB9A","5"),("LED3","K"))
N(pcn,"C1PN",("U8","C1P"),("C2","1")); N(pcn,"C1MN",("U8","C1M"),("C2","2"))
N(pcn,"C2PN",("U8","C2P"),("C3","1")); N(pcn,"C2MN",("U8","C2M"),("C3","2"))
N(pcn,"VPN",("U8","VP"),("C4","1")); N(pcn,"GND",("C4","2"))
N(pcn,"VMN",("U8","VM"),("C5","1")); N(pcn,"GND",("C5","2"))
for half,u in ((0,"U11"),(1,"U12")):
    N(pcn,"GND",(u,"!G1"),(u,"!G2"))
    for b in range(8):
        N(pcn,"A%d"%(half*8+b),(u,"A%d"%(b+1)))
        N(pcn,"MA%d"%(half*8+b),(u,"Y%d"%(b+1)))
N(pcn,"GND",("U13","!G1"),("U13","!G2"))
for b in range(8): N(pcn,"MD%d"%b,("U13","Y%d"%(b+1)))
for arr,(rm,lm,pre) in enumerate((("RM1","LM1","MA"),("RM2","LM2","MA"),("RM3","LM3","MD"))):
    off=8 if arr==1 else 0
    for b in range(8):
        sig="%s%d"%(pre,off+b)
        N(pcn,sig,(rm,"A%d"%(b+1)))
        N(pcn,"ML%d_%d"%(arr,b),(rm,"B%d"%(b+1)),(lm,"A%d"%(b+1)))
        N(pcn,"GND",(lm,"K%d"%(b+1)))
N(pcn,"VCC",("RP1","1"))
N(pcn,"LEDP",("RP1","2"),("LED3","A"))
N(pcn,"GND",("U6","1A"),("U6","1B"))
N(pcn,"RTCX1",("U16","X1"),("X3","1")); N(pcn,"RTCX2",("U16","X2"),("X3","2"))
N(pcn,"VCC",("U16","VCC1")); N(pcn,"VBAT",("U16","VCC2"),("BT1","+"))
N(pcn,"GND",("U16","GND"),("BT1","-"))
N(pcn,"RTCCE",("U16","CE"),("J3","1")); N(pcn,"RTCSCLK",("U16","SCLK"),("J3","2"))
N(pcn,"RTCIO",("U16","IO"),("J3","3"))
# ---- 2nd serial channel: ACIA2 ($FF08/09) on MAX232 chan 2 -> DB9-B/JP2 ------
# Enable E2 = P4P AND CLKB, mirroring ACIA1's EEN. -P4 ($FF08 select from the
# port decoder) is inverted by the spare HEX14 gate (U18.6) and ANDed with CLKB
# in the spare 74HCT08 gate (U6.4).
pcic["U23"]=("6850","ACIA2")
N(pcn,"-P4",("U4","Y4"),("U18","6A")); N(pcn,"P4P",("U18","6Y"),("U6","4A"))
N(pcn,"CLKB",("U6","4B")); N(pcn,"E2",("U6","4Y"),("U23","E"))
for b in range(8): N(pcn,"D%d"%b,("U23","D%d"%b))
N(pcn,"VCC",("U23","CS0"),("U23","CS1")); N(pcn,"-P4",("U23","!CS2"))
N(pcn,"A0",("U23","RS")); N(pcn,"-MEMW",("U23","RW"))
N(pcn,"BCLK",("U23","TXCLK"),("U23","RXCLK"))
N(pcn,"GND",("U23","!CTS"),("U23","!DCD"))
N(pcn,"TXD2",("U23","TXD"),("U8","T2IN")); N(pcn,"RXD2",("U23","RXD"),("U8","R2OUT"))
N(pcn,"SOUT2",("U8","T2OUT"),("JP2","3")); N(pcn,"SIN2",("U8","R2IN"),("JP2","4"))
N(pcn,"S2TXD",("JP2","1"),("JP2","6"),("DB9B","3"))
N(pcn,"S2RXD",("JP2","2"),("JP2","5"),("DB9B","2"))
N(pcn,"GND",("DB9B","5"))
# ---- CF-IDE section (from cf-card; decode shared, refs U17-U22, J4/RN2/R6-7) --
pcic.update({"U17":("74245","DATA BUF"),"U18":("HEX14","74HCT14"),"U19":("7410","74HCT10"),
 "U20":("7410","74HCT10"),"U21":("GATES14","74HCT08"),"U22":("74374","CF HI-BYTE DNP")})
N(pcn,"IOPG",("U18","1A"))
N(pcn,"IOPGP",("U18","1Y"),("U19","1A"),("U19","2A"))
N(pcn,"-RD",("U18","2A")); N(pcn,"-MEMW",("U18","3A"))
N(pcn,"RDP",("U18","2Y"),("U20","1B")); N(pcn,"WRP",("U18","3Y"),("U20","2B"))
N(pcn,"A3",("U19","2C"),("U18","4A")); N(pcn,"A3N",("U18","4Y"),("U19","1C"))
N(pcn,"A4",("U19","1B"),("U19","2B"))
N(pcn,"-CS0",("U19","1Y"),("J4","37"),("U21","1A"))
N(pcn,"-CS1",("U19","2Y"),("J4","38"),("U21","1B"))
N(pcn,"-CFSEL",("U21","1Y"),("U18","5A"))
N(pcn,"CFSELP",("U18","5Y"),("U20","1A"),("U20","2A"))   # was 'SELP' on cf-card (renamed: io's SELP differs)
N(pcn,"CLKB",("U20","1C"),("U20","2C"))
N(pcn,"-IOR",("U20","1Y"),("J4","25"),("U17","DIR"),("U21","2A"))
N(pcn,"-IOW",("U20","2Y"),("J4","23"),("U21","2B"))
N(pcn,"-CFOE",("U21","2Y"),("U17","!OE"),("U21","3A"),("U21","3B"))
N(pcn,"ACTK",("U21","3Y"),("LED6","K"))
for b in range(8):
    N(pcn,"D%d"%b,("U17","A%d"%b))
    N(pcn,"CFD%d"%b,("U17","B%d"%b),("J4",str(17-2*b)))
for i,pin in enumerate(("35","33","36")): N(pcn,"A%d"%i,("J4",pin))
N(pcn,"-RES",("J4","1"))
N(pcn,"VCC",("RN2","COM"),("J4","29"))
N(pcn,"IORDY",("RN2","R1"),("J4","27"))
N(pcn,"-PDIAG",("RN2","R2"),("J4","34"))
N(pcn,"-DASP",("RN2","R3"),("J4","39"),("LED7","K"))
N(pcn,"GND",("J4","28"),*[("J4",p) for p in ("2","19","22","24","26","30","40")],
  ("U21","4A"),("U21","4B"),
  ("U19","3A"),("U19","3B"),("U19","3C"),("U20","3A"),("U20","3B"),("U20","3C"))
N(pcn,"VCC",("R6","1"),("R7","1"))
N(pcn,"LEDAC",("R6","2"),("LED6","A")); N(pcn,"LEDDA",("R7","2"),("LED7","A"))
for b,pin in enumerate(("4","6","8","10","12","14","16","18")):
    N(pcn,"CFD%d"%(8+b),("U22","D%d"%(b+1)),("J4",pin))
N(pcn,"VCC",("U22","!OC")); N(pcn,"GND",("U22","CLK"))
# ---- PS/2 section: ATmega328 signal processor + latch bridge ($FF58-5F) ------
# The '328 (U24) owns both PS/2 ports in firmware (5V-native, open-drain in
# software), doing framing/parity/ready/overrun. The bus sees the exact $FF58-5F
# registers through a latch bridge: 74688 (U25) window-compares A3-7 = 01011
# (enabled by IOPG) -> -PSSEL; two 74138s decode A0-2, one gated by -RD (read
# strobes), one by -MEMW (write strobes). Read registers are 74374 latches the
# '328 keeps loaded (PSADAT/PSAST/PSBDAT/PSBST), each tri-state-enabled by its
# read strobe; PSLINE + PSID are 74244 buffers. TX (host->device) is a firmware
# stub, so status writes are only DECODED (the '328 senses -WR1/-WR3) -- no
# write-data capture latch yet. PS/2 clock/data go via 10k pull-ups (open-drain).
pcic.update({"U24":("ATMEGA328","PS/2 MCU"),"U25":("74688","WIN CMP"),
 "U26":("74138","PS RD DEC"),"U27":("74138","PS WR DEC"),
 "U28":("74374","PSADAT"),"U29":("74374","PSAST"),"U30":("74374","PSBDAT"),
 "U31":("74374","PSBST"),"U32":("74244","PSLINE"),"U33":("74244","PSID K")})
# window compare: A3-7 vs 01011, enabled by IOPG (active low in the I/O page)
N(pcn,"IOPG",("U25","!G"))
N(pcn,"GND",("U25","P0"),("U25","Q0"),("U25","P1"),("U25","Q1"),("U25","P2"),("U25","Q2"))
N(pcn,"A3",("U25","P3")); N(pcn,"A4",("U25","P4")); N(pcn,"A5",("U25","P5"))
N(pcn,"A6",("U25","P6")); N(pcn,"A7",("U25","P7"))
N(pcn,"VCC",("U25","Q3"),("U25","Q4"),("U25","Q6"))    # target bits A3,A4,A6 = 1
N(pcn,"GND",("U25","Q5"),("U25","Q7"))                 # target bits A5,A7 = 0
N(pcn,"-PSSEL",("U25","!PEQ"),("U26","!G2A"),("U27","!G2A"))
# register decode: reads gated by -RD, writes by -MEMW
N(pcn,"A0",("U26","A"),("U27","A")); N(pcn,"A1",("U26","B"),("U27","B"))
N(pcn,"A2",("U26","C"),("U27","C")); N(pcn,"VCC",("U26","G1"),("U27","G1"))
N(pcn,"-RD",("U26","!G2B")); N(pcn,"-MEMW",("U27","!G2B"))
N(pcn,"-RR0",("U26","Y0"),("U28","!OC"),("U24","PD0"))   # PSADAT read (+ '328 clears ready)
N(pcn,"-RR1",("U26","Y1"),("U29","!OC"))                 # PSAST read
N(pcn,"-RR2",("U26","Y2"),("U30","!OC"),("U24","PD1"))   # PSBDAT read (+ '328 clears ready)
N(pcn,"-RR3",("U26","Y3"),("U31","!OC"))                 # PSBST read
N(pcn,"-RR4",("U26","Y4"),("U32","!G1"),("U32","!G2"))   # PSLINE read
N(pcn,"-RR6",("U26","Y6"),("U33","!G1"),("U33","!G2"))   # PSID read
N(pcn,"-WR1",("U27","Y1"),("U24","PC4"))                 # PSAST write -> '328 sense
N(pcn,"-WR3",("U27","Y3"),("U24","PC5"))                 # PSBST write -> '328 sense
# read latches: D = '328 MB[0:7] bus, Q -> P8X D0-7, CLK from '328 load lines
_MB=["PB0","PB1","PB2","PB3","PB4","PB5","PD6","PD7"]
for b in range(8):
    N(pcn,"MB%d"%b,("U24",_MB[b]),
      ("U28","D%d"%(b+1)),("U29","D%d"%(b+1)),("U30","D%d"%(b+1)),("U31","D%d"%(b+1)))
    N(pcn,"D%d"%b,("U28","Q%d"%(b+1)),("U29","Q%d"%(b+1)),("U30","Q%d"%(b+1)),
      ("U31","Q%d"%(b+1)),("U32","Y%d"%(b+1)),("U33","Y%d"%(b+1)))
N(pcn,"LDA",("U24","PC0"),("U28","CLK")); N(pcn,"LDSA",("U24","PC1"),("U29","CLK"))
N(pcn,"LDB",("U24","PC2"),("U30","CLK")); N(pcn,"LDSB",("U24","PC3"),("U31","CLK"))
# PSLINE buffer: 4 live PS/2 lines -> D0-3; D4-7 strapped low
N(pcn,"PS2CKA",("U32","A1")); N(pcn,"PS2DA",("U32","A2"))
N(pcn,"PS2CKB",("U32","A3")); N(pcn,"PS2DB",("U32","A4"))
N(pcn,"GND",("U32","A5"),("U32","A6"),("U32","A7"),("U32","A8"))
# PSID buffer: strap to 0x4B ('K'): bit0..7 = 1,1,0,1,0,0,1,0
N(pcn,"VCC",("U33","A1"),("U33","A2"),("U33","A4"),("U33","A7"))
N(pcn,"GND",("U33","A3"),("U33","A5"),("U33","A6"),("U33","A8"))
# ATmega328 PS/2 lines, power, reset/ICSP. VCC(7)/GND(8) auto-wired by card().
N(pcn,"PS2CKA",("U24","PD2")); N(pcn,"PS2DA",("U24","PD4"))
N(pcn,"PS2CKB",("U24","PD3")); N(pcn,"PS2DB",("U24","PD5"))
N(pcn,"VCC",("U24","AVCC")); N(pcn,"GND",("U24","GND2"))
N(pcn,"PS2CKA",("PS2A","5")); N(pcn,"PS2DA",("PS2A","1"))
N(pcn,"GND",("PS2A","3")); N(pcn,"VCC",("PS2A","4"))
N(pcn,"PS2CKB",("PS2B","5")); N(pcn,"PS2DB",("PS2B","1"))
N(pcn,"GND",("PS2B","3")); N(pcn,"VCC",("PS2B","4"))
N(pcn,"VCC",("RN3","COM"))
N(pcn,"PS2CKA",("RN3","R1")); N(pcn,"PS2DA",("RN3","R2"))
N(pcn,"PS2CKB",("RN3","R3")); N(pcn,"PS2DB",("RN3","R4"))
# ICSP (AVR 2x3): 1 MISO(PB4/MB4) 2 VCC 3 SCK(PB5/MB5) 4 MOSI(PB3/MB3) 5 !RESET 6 GND
N(pcn,"MB4",("JICSP","1")); N(pcn,"VCC",("JICSP","2")); N(pcn,"MB5",("JICSP","3"))
N(pcn,"MB3",("JICSP","4")); N(pcn,"-RESET",("JICSP","5"),("U24","!RESET"),("RRST","1"))
N(pcn,"GND",("JICSP","6")); N(pcn,"VCC",("RRST","2"))
# ---- small parts: I/O (unchanged refs) + CF (renumbered to avoid collisions) --
pcsm={"X2":("OSC","2.4576MHZ"),"SW1":("DIP8SW","INPUT"),"RNP":("SIP9","8X10K"),
 "RL1":("RNISO8","8X330R"),"LA1":("LEDARR8","8-LED BAR"),
 "RM1":("RNISO8","8X330R"),"LM1":("LEDARR8","A0-7"),
 "RM2":("RNISO8","8X330R"),"LM2":("LEDARR8","A8-15"),
 "RM3":("RNISO8","8X330R"),"LM3":("LEDARR8","D0-7"),
 "C2":("CAP","1uF"),"C3":("CAP","1uF"),"C4":("CAP","1uF"),
 "C5":("CAP","1uF"),"RP1":("RES","1K"),"LED3":("LED","PWR-GRN"),
 "R4":("RES","1K"),"LED4":("LED","IOSEL-YEL"),
 "X3":("XTAL32","32.768KHZ"),"BT1":("COIN","CR2032"),"J3":("HDR3","RTC 3-WIRE"),
 "DB9A":("DSUB9F","SERIAL1"),"DB9B":("DSUB9F","SERIAL2"),
 "JP1":("JMP2X3","S1 SWAP"),"JP2":("JMP2X3","S2 SWAP"),
 "PS2A":("MINIDIN6","PS2-KBD"),"PS2B":("MINIDIN6","PS2-MOUSE"),
 "RN3":("SIP9","4X10K"),"JICSP":("JMP2X3","ICSP"),"RRST":("RES","10K"),
 "J4":("IDE40","IDE-40"),"RN2":("SIP9","8X10K"),
 "R6":("RES","1K"),"LED6":("LED","ACT-YEL"),
 "R7":("RES","330R"),"LED7":("LED","DASP-GRN")}
# PARKED 2026-09-19: the io+cf+ps2 combination was reverted back to three
# separate cards (io-card + cf-card already exist; ps2-card built standalone
# below). The peripheral files moved to hardware/parked/peripheral-card/. The
# netlist above is kept intact so the combined card can return whole, but it is NO
# LONGER registered as a card (not in CARDS, not built/checked). To un-park:
# restore the git mv and drop the `if PARK_PERIPHERAL` guard.
PARK_PERIPHERAL = True
if not PARK_PERIPHERAL:
    card("peripheral-card","P8X PERIPHERAL CARD REV A - I/O + CF-IDE + PS/2",pcic,pcsm,pcn,
     {"D%d"%i for i in range(8)}|{"A%d"%i for i in range(16)}|
     {"DOE%d"%i for i in range(4)}|{"DLD%d"%i for i in range(4)}|{"CLKB","-RES"},
     emit_files=False)

# ===================== PS/2 CARD rev A ($FF58-5F) =============================
# Standalone keyboard+mouse card, split back out of the parked peripheral card
# (2026-09-19). Same agreed design: an ATmega328 (U13) owns both PS/2 ports in
# firmware (5V-native open-drain -- NO level shift; the TXS0102 is only the FPGA
# path), and a latch bridge presents the exact $FF58-5F register window on the bus.
# Front-end decode is now LOCAL (the peripheral shared it with I/O+CF): U1 7430
# = $FFxx page, U2/U3 74138 = DOE->-RD / DLD->-MEMW. Window compare U4 74688
# (A3-7 = 01011 -> -PSSEL); U5/U6 74138 decode A0-2 for read/write strobes; U7-U10
# 74374 are the PSADAT/PSAST/PSBDAT/PSBST read latches the '328 keeps loaded; U11
# 74244 = PSLINE live-line read, U12 74244 = PSID 'K' presence buffer. TX
# (host->device) is a firmware stub, so status writes are only decoded (the '328
# senses -WR1/-WR3). See hardware/ps2-card/p8x-ps2-card-theory.md.
n={}
ic={"U1":("7430","IO PAGE"),"U2":("74138","DOE DEC"),"U3":("74138","DLD DEC"),
    "U4":("74688","WIN CMP"),"U5":("74138","PS RD DEC"),"U6":("74138","PS WR DEC"),
    "U7":("74374","PSADAT"),"U8":("74374","PSAST"),"U9":("74374","PSBDAT"),
    "U10":("74374","PSBST"),"U11":("74244","PSLINE"),"U12":("74244","PSID K"),
    "U13":("ATMEGA1284","PS/2 MCU")}
# local front-end decode (page + DOE/DLD), same as the shared set on other cards
for i in range(8): N(n,"A%d"%(8+i),("U1","ABCDEFGH"[i]))
N(n,"IOPG",("U1","Y"))
for u,fld in (("U2","DOE"),("U3","DLD")):
    for i,pn in enumerate(("A","B","C")): N(n,"%s%d"%(fld,i),(u,pn))
    N(n,"%s3"%fld,(u,"!G2A")); N(n,"VCC",(u,"G1")); N(n,"GND",(u,"!G2B"))
N(n,"-RD",("U2","Y7")); N(n,"-MEMW",("U3","Y7"))
# window compare: A3-7 vs 01011, enabled by IOPG (active low in the I/O page)
N(n,"IOPG",("U4","!G"))
N(n,"GND",("U4","P0"),("U4","Q0"),("U4","P1"),("U4","Q1"),("U4","P2"),("U4","Q2"))
N(n,"A3",("U4","P3")); N(n,"A4",("U4","P4")); N(n,"A5",("U4","P5"))
N(n,"A6",("U4","P6")); N(n,"A7",("U4","P7"))
N(n,"VCC",("U4","Q3"),("U4","Q4"),("U4","Q6"))         # target bits A3,A4,A6 = 1
N(n,"GND",("U4","Q5"),("U4","Q7"))                     # target bits A5,A7 = 0
N(n,"-PSSEL",("U4","!PEQ"),("U5","!G2A"),("U6","!G2A"))
# register decode: reads gated by -RD, writes by -MEMW
N(n,"A0",("U5","A"),("U6","A")); N(n,"A1",("U5","B"),("U6","B"))
N(n,"A2",("U5","C"),("U6","C")); N(n,"VCC",("U5","G1"),("U6","G1"))
N(n,"-RD",("U5","!G2B")); N(n,"-MEMW",("U6","!G2B"))
N(n,"-RR0",("U5","Y0"),("U7","!OC"),("U13","PD0"))     # PSADAT read (+ MCU clears ready)
N(n,"-RR1",("U5","Y1"),("U8","!OC"))                   # PSAST read
N(n,"-RR2",("U5","Y2"),("U9","!OC"),("U13","PD1"))     # PSBDAT read (+ MCU clears ready)
N(n,"-RR3",("U5","Y3"),("U10","!OC"))                  # PSBST read
N(n,"-RR4",("U5","Y4"),("U11","!G1"),("U11","!G2"))    # PSLINE read
N(n,"-RR6",("U5","Y6"),("U12","!G1"),("U12","!G2"))    # PSID read
N(n,"-WR1",("U6","Y1"),("U13","PC4"))                  # PSAST write -> MCU sense
N(n,"-WR3",("U6","Y3"),("U13","PC5"))                  # PSBST write -> MCU sense
# read latches: D = MCU MB[0:7] bus (PA port), Q -> P8X D0-7, CLK from MCU load lines
_MB=["PA0","PA1","PA2","PA3","PA4","PA5","PA6","PA7"]
for b in range(8):
    N(n,"MB%d"%b,("U13",_MB[b]),
      ("U7","D%d"%(b+1)),("U8","D%d"%(b+1)),("U9","D%d"%(b+1)),("U10","D%d"%(b+1)))
    N(n,"D%d"%b,("U7","Q%d"%(b+1)),("U8","Q%d"%(b+1)),("U9","Q%d"%(b+1)),
      ("U10","Q%d"%(b+1)),("U11","Y%d"%(b+1)),("U12","Y%d"%(b+1)))
N(n,"LDA",("U13","PC0"),("U7","CLK")); N(n,"LDSA",("U13","PC1"),("U8","CLK"))
N(n,"LDB",("U13","PC2"),("U9","CLK")); N(n,"LDSB",("U13","PC3"),("U10","CLK"))
# PSLINE buffer: 4 live PS/2 lines -> D0-3; D4-7 strapped low
N(n,"PS2CKA",("U11","A1")); N(n,"PS2DA",("U11","A2"))
N(n,"PS2CKB",("U11","A3")); N(n,"PS2DB",("U11","A4"))
N(n,"GND",("U11","A5"),("U11","A6"),("U11","A7"),("U11","A8"))
# PSID buffer: strap to 0x4B ('K'): bit0..7 = 1,1,0,1,0,0,1,0
N(n,"VCC",("U12","A1"),("U12","A2"),("U12","A4"),("U12","A7"))
N(n,"GND",("U12","A3"),("U12","A5"),("U12","A6"),("U12","A8"))
# ATmega1284 PS/2 lines, power. VCC(10)/GND(11) auto-wired by card(); tie AVCC + 2nd GND.
N(n,"PS2CKA",("U13","PD2")); N(n,"PS2DA",("U13","PD4"))
N(n,"PS2CKB",("U13","PD3")); N(n,"PS2DB",("U13","PD5"))
N(n,"VCC",("U13","AVCC")); N(n,"GND",("U13","GND2"))
# status LEDs, driven straight off the MCU (no one-shot -- firmware stretches the
# blink): PB0 = keyboard-read activity, PB1 = mouse-read activity, PB2 = keystroke
# available (lit while a kbd byte waits). Plus a plain power LED on VCC.
N(n,"LKR",("U13","PB0"),("RKR","2")); N(n,"LKRA",("RKR","1"),("LEDKR","A")); N(n,"GND",("LEDKR","K"))
N(n,"LMR",("U13","PB1"),("RMR","2")); N(n,"LMRA",("RMR","1"),("LEDMR","A")); N(n,"GND",("LEDMR","K"))
N(n,"LKA",("U13","PB2"),("RKA","2")); N(n,"LKAA",("RKA","1"),("LEDKA","A")); N(n,"GND",("LEDKA","K"))
N(n,"VCC",("RPWR","2")); N(n,"LPWRA",("RPWR","1"),("LEDPWR","A")); N(n,"GND",("LEDPWR","K"))
# PS/2 sockets + 10k open-drain pull-ups (RN1)
N(n,"PS2CKA",("PS2A","5")); N(n,"PS2DA",("PS2A","1"))
N(n,"GND",("PS2A","3")); N(n,"VCC",("PS2A","4"))
N(n,"PS2CKB",("PS2B","5")); N(n,"PS2DB",("PS2B","1"))
N(n,"GND",("PS2B","3")); N(n,"VCC",("PS2B","4"))
N(n,"VCC",("RN1","COM"))
N(n,"PS2CKA",("RN1","R1")); N(n,"PS2DA",("RN1","R2"))
N(n,"PS2CKB",("RN1","R3")); N(n,"PS2DB",("RN1","R4"))
N(n,"GND",("PS2A","SH"),("PS2B","SH"))                 # metal shield tabs -> GND
# ICSP (AVR 2x3): 1 MISO(PB6) 2 VCC 3 SCK(PB7) 4 MOSI(PB5) 5 !RESET 6 GND. On the
# 1284P the SPI pins are dedicated (not shared with the MB data bus, which is on PA).
N(n,"MISO",("JICSP","1"),("U13","PB6")); N(n,"VCC",("JICSP","2")); N(n,"SCK",("JICSP","3"),("U13","PB7"))
N(n,"MOSI",("JICSP","4"),("U13","PB5")); N(n,"-RESET",("JICSP","5"),("U13","!RESET"),("RRST","1"),("RRB","2"))
N(n,"GND",("JICSP","6")); N(n,"VCC",("RRST","2"))
# Bus reset -> '328 reset, through a 470R series isolation resistor (RRB). A system
# -RES (push-pull driven by the control card) pulls -RESET below the AVR threshold
# via the RRST(10k)/RRB(470R) divider, so a system reset re-inits the '328. During
# ICSP the programmer pulls the LOCAL -RESET node low and RRB keeps that off the
# bus, so it neither fights the -RES driver nor resets the rest of the machine.
N(n,"-RES",("RRB","1"))
sm={"PS2A":("MINIDIN6","PS2-KBD"),"PS2B":("MINIDIN6","PS2-MOUSE"),
    "RN1":("SIP9","4X10K"),"JICSP":("JMP2X3","ICSP"),"RRST":("RES","10K"),
    "RRB":("RES","470R"),
    "LEDPWR":("LED","PWR-GRN"),"RPWR":("RES","1K"),
    "LEDKR":("LED","KBD-RD-YEL"),"RKR":("RES","1K"),
    "LEDMR":("LED","MSE-RD-YEL"),"RMR":("RES","1K"),
    "LEDKA":("LED","KEY-AVAIL-GRN"),"RKA":("RES","1K")}
card("ps2-card","P8X PS/2 CARD REV A - KEYBOARD + MOUSE (ATmega1284, $FF58-5F)",ic,sm,n,
 {"D%d"%i for i in range(8)}|{"A%d"%i for i in range(16)}|
 {"DOE%d"%i for i in range(4)}|{"DLD%d"%i for i in range(4)}|{"-RES"},
 emit_files=False)

# ===================== MEMORY CARD rev E ======================================
# Built through the shared card() helper like every other logic card (placement
# is auto — final layout is done in Fusion/Eagle). card() supplies J1, the per-IC
# decoupling caps, the IC power pins, and the J1 bus/power wiring derived from
# used_bus + busnet(). So this only declares the functional netlist — and routing
# J1 via busnet() means the rev-D even-pin spares are no longer tied to GND.
ic={"U1":("MEM28K8","28C256"),"U2":("MEM28K8","62256"),
 "U3":("74245","74HCT245"),"U4":("7430","74HCT30"),
 "U5":("74138","DOE DEC"),"U6":("74138","DLD DEC"),
 "U7":("GATES14","74HCT00"),"U8":("GATES14","74HCT32"),"U9":("GATES14","74HCT08"),
 "U10":("MEM28K8","62256"),   # rev E: 2nd SRAM, RAM $2000-$FEFF (56K); U10 low 24K used
 "U11":("GATES14","74HCT32")} # rev E: ROM 8K decode — one added OR, ROM !CE = OR(A13|A14, A15)
sm={"RP1":("RES","1K"),"LED3":("LED","PWR-GRN"),
 "RS1":("RES","1K"),"LED2":("LED","ROM-YEL"),
 "RS2":("RES","1K"),"LED4":("LED","RAM-YEL"),
 "RS3":("RES","1K"),"LED5":("LED","RD-GRN"),
 "RS4":("RES","1K"),"LED6":("LED","WR-RED"),
 "RS5":("RES","1K"),"LED7":("LED","RAM2-YEL"),   # rev E: U10 ($2000-$7FFF) bank LED
 # ROM write-protect jumper (3-pin select on the 28C256 !WE: 1-2 = -WE writable
 # [default], 2-3 = VCC write-protected; RAM stays on -WE).
 "JWP":("HDR3","ROM-WP")}
mcn={}
def mnet(n,*p): mcn.setdefault(n,[]).extend(p)
for i in range(8):
    mnet("D%d"%i,("U3","A%d"%i))
    mnet("MD%d"%i,("U3","B%d"%i),("U1","IO%d"%i),("U2","IO%d"%i),("U10","IO%d"%i))
for i in range(16):
    pins=[]
    if i<15: pins+=[("U1","A%d"%i),("U2","A%d"%i),("U10","A%d"%i)]
    if 8<=i<=14: pins.append(("U4","ABCDEFG"[i-8]))
    if i==13: pins.append(("U8","4A"))                             # rev E: A13 -> Q=OR(A13,A14) (ROM 8K decode)
    if i==14: pins.append(("U8","4B"))                             # A14 -> Q=OR(A13,A14)
    if i==15: pins+=[("U4","H"),("U7","1A"),("U11","1B"),("U7","2A"),("U7","2B")]  # A15 -> ROM8CE OR + -RAMCE/A15N
    mnet("A%d"%i,*pins)
mnet("-IOPG",("U4","Y"),("U7","1B"))
mnet("-RAMCE",("U7","1Y"),("U2","!CE"))
# rev E memory map: 8K ROM ($0000-$1FFF) + 56K RAM ($2000-$FEFF) across two 62256.
# NOTE (2026-09-14): the EMULATOR/FPGA now treat $1800-$1FFF as RAM (a 6K ROM
#   window, TPABASE dropped to $5900); this TTL schematic still decodes the full
#   8K ROM below and would need a decode mod ($1800-$1FFF -> RAM) to match.
#   U1  ROM(8K)  !CE = OR(A13|A14, A15)        -> $0000-$1FFF  (8K window; A13 added)
#   U10 62256    !CE = NAND(!A15, A13|A14)     -> $2000-$7FFF  (low 24K used; deselected
#                                                              in the $0000-$1FFF ROM page)
#   U2  62256    !CE = -RAMCE = NAND(A15,-IOPG)-> $8000-$FEFF (unchanged; I/O page carved out)
# rev E vs rev D: the ROM window halved to 8K and the RAM floor dropped to $2000 (OS loads
# at $2000). Realized by folding A13 into the decode with ONE added 2-input gate (U11.1),
# reusing the rev-D gates in place:
#   Q      = OR(A13,A14)      -> U8.4  (was rev-D ROMCE=OR(A14,A15); A15 input moves to U11)
#   ROM8CE = OR(Q, A15)       -> U11.1 (the one new gate) = A13|A14|A15 = ROM !CE
#   -RAM2CE= NAND(A15N, Q)    -> U7.3  (was rev-D NAND(A15N,A14); A14 input becomes Q)
# U11 is a 74HCT32; only gate 1 is used (gates 2-4 tied off). Its 100nF decoupling cap is
# C11, added automatically by card() like every other IC.
mnet("Q",("U8","4Y"),("U7","3B"),("U11","1A"))        # U8.4 = OR(A13,A14); feeds ROM OR + RAM2 NAND
mnet("ROM8CE",("U11","1Y"),("U1","!CE"),("U8","3A"))  # U11.1 = OR(Q,A15) = ROM !CE; also ROM-LED select
mnet("A15N",("U7","2Y"),("U7","3A"))                  # U7.2 = NAND(A15,A15) = !A15
mnet("-RAM2CE",("U7","3Y"),("U10","!CE"),("U7","4A"),("U7","4B"))   # U7.3 = NAND(A15N, Q); also feed the bank LED inverter
# U10 bank-select LED: U7's last spare NAND inverts -RAM2CE to active-high
# (HIGH when $2000-$7FFF is addressed) and sources the LED through RS5. (It's a
# select indicator, not -BOE-gated like ROM/RAM/RD/WR — only one spare gate left.)
mnet("RAM2ON",("U7","4Y"),("RS5","1"))
mnet("LEDRA2",("RS5","2"),("LED7","A"))
for i in range(4):
    mnet("DOE%d"%i,("U5",["A","B","C","!G2A"][i]))
    mnet("DLD%d"%i,("U6",["A","B","C","!G2A"][i]))
mnet("-RD",("U5","Y7"),("U1","!OE"),("U2","!OE"),("U10","!OE"),("U3","DIR"),("U9","1A"))
mnet("-MEMW",("U6","Y7"),("U8","1A"),("U9","1B"))
mnet("CLK",("U8","1B"))
# RAM !WE is always on -WE; ROM !WE routes through the JWP select header so it
# can be write-protected (jumper 2-3 -> VCC) without affecting RAM writes.
mnet("-WE",("U8","1Y"),("U2","!WE"),("U10","!WE"),("JWP","1"))
mnet("ROMWE",("JWP","2"),("U1","!WE"))   # header centre -> 28C256 !WE
mnet("VCC",("JWP","3"))                   # protect position: !WE held high
mnet("-BOE",("U9","1Y"),("U3","!OE"))
# functional ties only; card() adds the J1 power/bus pins (via busnet, so the
# even-pin spares stay OFF GND) plus every IC's own VCC/GND supply pin.
mnet("VCC",("U5","G1"),("U6","G1"))
mnet("GND",("U5","!G2B"),("U6","!G2B"),
  ("U9","4A"),("U9","4B"),         # U7 gates 2,3,4 decode RAM2 (A15N/Q NAND) + drive the bank LED
  ("U11","2A"),("U11","2B"),("U11","3A"),("U11","3B"),("U11","4A"),("U11","4B"),  # U11 spare OR gates tied off
  ("LED3","K"),("LED7","K"))       # U8.4 ORs A13,A14 (Q); U11.1 ORs Q,A15 (ROM !CE); U9.4 still spare
mnet("-BOE",("U8","2B"),("U8","3B"))
mnet("-RAMCE",("U8","2A"))
mnet("-RD",("U9","2A"),("U9","2B"))
mnet("-MEMW",("U9","3A"),("U9","3B"))
mnet("LEDP",("RP1","2"),("LED3","A"))
mnet("LEDRO",("RS1","2"),("LED2","A")); mnet("ROMK",("U8","3Y"),("LED2","K"))
mnet("LEDRA",("RS2","2"),("LED4","A")); mnet("RAMK",("U8","2Y"),("LED4","K"))
mnet("LEDRD",("RS3","2"),("LED5","A")); mnet("RDK",("U9","2Y"),("LED5","K"))
mnet("LEDWR",("RS4","2"),("LED6","A")); mnet("WRK",("U9","3Y"),("LED6","K"))
mnet("VCC",("RP1","1"),("RS1","1"),("RS2","1"),("RS3","1"),("RS4","1"))
card("memory-card","P8X MEMORY CARD REV E",ic,sm,mcn,
 {"D%d"%i for i in range(8)}|{"A%d"%i for i in range(16)}|
 {"DOE%d"%i for i in range(4)}|{"DLD%d"%i for i in range(4)}|{"CLK"})

# ===================== BACKPLANE rev C ========================================
# NSLOT: number of DIN41612 bus slots. Dropped 10 -> 8 (2026-09-18) so the KiCad
# backplane's parallel bus fits: at 10 slots the dense comb left ~11 single-pitch
# hops the autorouter couldn't finish; 8 slots (wider channels + two fewer hops
# per net) routes clean. Still ample -- the active cards are control/regbank/alu/
# memory/peripheral (+headroom). The Eagle board below (frozen, EMIT-gated) tracks
# the same constant so it stays self-consistent if ever re-emitted.
NSLOT=8
bps={}
for i in range(NSLOT):
    bps["J%d"%(i+1)]=("DIN96","SLOT%d"%(i+1),35.56+101.6*(i%5),38.10-281.94*(i//5))
small=[("J11","TB4","PWR-5V",35.56),("C11","CAPP","470uF",86.36),("C12","CAPP","470uF",137.16),
 ("RN1","SIP9","8X10K",187.96),("R2","RES","100R",238.76),("C13","CAP","150pF",289.56),
 ("R3","RES","100R",340.36),("C14","CAP","150pF",391.16),("R1","RES","1K",441.96),("LED1","LED","PWR",492.76),
 # -IRQ (B29) is a wired-OR line: cards assert it with open-drain drivers (74HC07),
 # so it has NO high state of its own. R4 is that high state — one 10k pull-up on
 # the backplane serves all slots and is always present. -RES gets nothing: the
 # control card drives it push-pull (74HCT14 + power-on RC), so there is nothing to
 # pull against. See hardware/backplane/p8x-bus-definition.md sec 3.12.
 ("R4","RES","10K",543.56)]
for ref,dev,val,x in small: bps[ref]=(dev,val,x,-635.0)
bpn={}
def bnet(n,*p): bpn.setdefault(n,[]).extend(p)
for i in range(NSLOT):
    for pin in ALLPINS: bnet(busnet(pin),("J%d"%(i+1),pin))
bnet("VCC",("J11","1"),("J11","2"),("C11","+"),("C12","+"),("RN1","COM"),("R1","1"),("R4","2"),
     *[("C%d"%(i+1),"1") for i in range(NSLOT)])
bnet("IRQ",("R4","1"))                                   # 10k pull-up: wired-OR high state
bnet("GND",("J11","3"),("J11","4"),("C11","-"),("C12","-"),("LED1","K"),("C13","2"),("C14","2"),
     *[("C%d"%(i+1),"2") for i in range(NSLOT)])
for i in range(NSLOT): bps["C%d"%(i+1)]=("CAP1","100nF",35.56+50.8*i,-723.9)
for b in range(8): bnet("D%d"%b,("RN1","R%d"%(b+1)))
bnet("CLK",("R2","1")); bnet("CLK_T",("R2","2"),("C13","1"))
bnet("CLKB",("R3","1")); bnet("CLKB_T",("R3","2"),("C14","1"))
bnet("LED_A",("R1","2"),("LED1","A"))

def backplane_rep():
    """Representative single-slot view of the backplane for the traditional-style
    schematic PDF. All slots are wired in parallel, so drawing one keeps it
    readable. Returns (title, parts, nets) shaped for
    render_traditional_auto.draw_card, so the backplane renders through the SAME
    auto-router as every card: wires connect pin-to-pin from the netlist by
    construction (no hand-placed coordinates), and draw_card's coverage assertion
    guarantees every pin is drawn. Mirrors the real backplane nets above with one
    J1 and one representative decoupling cap. J1 pins come from busnet(), so a bus
    change flows in automatically — the schematic cannot silently drop a signal."""
    parts={"J1":("DIN96","1 OF %d SLOTS (PARALLEL)"%NSLOT),
           "J11":("TB4","PWR-5V"),"C11":("CAPP","470uF"),"C12":("CAPP","470uF"),
           "RN1":("SIP9","8X10K"),"R2":("RES","100R DNP"),"C13":("CAP","150pF DNP"),
           "R3":("RES","100R DNP"),"C14":("CAP","150pF DNP"),
           "R1":("RES","1K"),"LED1":("LED","PWR"),
           "R4":("RES","10K"),"C1":("CAP1","100nF x%d"%NSLOT)}
    n={}
    def a(net,*p): n.setdefault(net,[]).extend(p)
    for pin in ALLPINS: a(busnet(pin),("J1",pin))          # every bus pin -> its net
    a("VCC",("J11","1"),("J11","2"),("C11","+"),("C12","+"),
            ("RN1","COM"),("R1","1"),("R4","2"),("C1","1"))
    a("GND",("J11","3"),("J11","4"),("C11","-"),("C12","-"),
            ("LED1","K"),("C13","2"),("C14","2"),("C1","2"))
    a("IRQ",("R4","1"))                                   # wired-OR pull-up
    for b in range(8): a("D%d"%b,("RN1","R%d"%(b+1)))       # D0-7 pull-ups
    a("CLK",("R2","1"));  a("CLK_T",("R2","2"),("C13","1"))
    a("CLKB",("R3","1")); a("CLKB_T",("R3","2"),("C14","1"))
    a("LED_A",("R1","2"),("LED1","A"))
    return ("P8X %d-SLOT BACKPLANE REV C"%NSLOT,parts,n)

if EMIT:
    write_sch("backplane/p8x-backplane.sch","P8X %d-SLOT BACKPLANE REV C"%NSLOT,bps,bpn)
    validate("backplane/p8x-backplane.sch",bps,bpn)
X0=15.24; P=25.4
def sx(i): return X0+P*i
def py(n): return G*(38-n)
# FABC96S footprint centres its pad field on the element origin (pads y=+/-39.37,
# rows A/B/C at x=-2.54/0/+2.54). Place each slot element at (sx(i)-2.54, EY) so
# the pin field sits on the 109mm board and the A/B/C pads land at the columns
# below; py(n) (the old pin-y) still matches because EY+39.37 = 93.98.
EY=54.61
def padx(i,row): return sx(i)+{"A":-5.08,"B":-2.54,"C":0.0}[row]   # FABC96S pad x for slot i
bpb={}
for i in range(NSLOT): bpb["J%d"%(i+1)]=("DIN96","SLOT%d"%(i+1),sx(i)-2.54,EY)
# RN1 pulled off the slot-10 connector into the end zone (was 246.38, hard up
# against the C column at 243.84). Its R1..R8 pads still land on the row-3..10
# A-row D-bus traces, which are extended to follow it (see xe below).
bpb["RN1"]=("SIP9","8X10K",252.0,91.44)
# Ring-reduction (clock AC termination) parked in the lengthened end zone, right
# of RN1 and clear of every slot/bus column (x>=263). Each chain runs left->right:
# clock in -> RTn (R0, pad1=CLK side, pad2=node) -> CTn (node -> GND via pour).
bpb["R2"]=("RES","100R",264.0,96.0)
bpb["C13"]=("CAP","150pF",279.24,96.0)
bpb["R3"]=("RES","100R",264.0,80.0)
bpb["C14"]=("CAP","150pF",279.24,80.0)
bpb["R4"]=("RES","10K",264.0,64.0)                       # -IRQ wired-OR pull-up, end zone
# Power-entry cluster, pinned to the front (left) edge in the front bay opened by
# the XOFF shift below. C11/C12 spread to 23mm apart (was ~10). R1/LED1 brought
# forward toward the front edge. These five are excluded from the X/Y shifts.
bpb["J11"]=("TB4","PWR-5V",9.0,95.0)
bpb["C11"]=("CAPP","470uF",9.0,68.0); bpb["C12"]=("CAPP","470uF",9.0,45.0)
for s in range(NSLOT): bpb["C%d"%(s+1)]=("CAP1","100nF",sx(s)+G,109.0)   # up off the slot connectors
bpb["R1"]=("RES","1K",5.08,3.0); bpb["LED1"]=("LED","PWR",21.0,3.0)
wires={}; viad={}
def wadd(n,*w): wires.setdefault(n,[]).extend(w)
def vadd(n,*v): viad.setdefault(n,[]).extend(v)
for n in range(3,31):
    y=py(n)
    nA=busnet("A%d"%n); xe=252.0 if 3<=n<=10 else padx(NSLOT-1,"A")   # rows 3..N reach RN1
    wadd(nA,(padx(0,"A"),y,xe,y,1,0.4))
    nC=busnet("C%d"%n)
    wadd(nC,(padx(0,"C"),y,padx(NSLOT-1,"C"),y,16,0.4))
# Clock taps to the end-zone terminators. Routed entirely on layer 1 in the free
# channel right of the bus columns (A-row copper ends at 246.38, so x=250/253
# risers cross no other net), straight to RTn pad1; no layer change/via needed.
wadd("CLK",(padx(NSLOT-1,"A"),py(24),256.0,py(24),1,0.4),
           (256.0,py(24),256.0,96.0,1,0.4),
           (256.0,96.0,264.0,96.0,1,0.4))
wadd("CLK_T",(274.16,96.0,279.24,96.0,1,0.4))
wadd("CLKB",(padx(NSLOT-1,"A"),py(25),259.0,py(25),1,0.4),
            (259.0,py(25),259.0,80.0,1,0.4),
            (259.0,80.0,264.0,80.0,1,0.4))
wadd("CLKB_T",(274.16,80.0,279.24,80.0,1,0.4))
wadd("LED_A",(15.24,3.0,21.0,3.0,1,0.4))   # R1 pad2 -> LED1 anode (both at front)
# Route the non-ground B-row signals slot-to-slot: B27=CLRC, B28=BSEL, B29=IRQ,
# B30=SPARE11, plus the rev-D even-pin spares B4..B26 (SPARE12..23). Odd B pins
# stay ground guards (handled by the GND pour).
for nn in range(3,31):
    net=busnet("B%d"%nn)
    if net in ("GND","VCC"): continue
    y=py(nn)
    wadd(net,(sx(0)-2.54,y-1.27,sx(NSLOT-1)-2.54,y-1.27,1,0.4))
    for i in range(NSLOT):
        wadd(net,(sx(i)-2.54,y,sx(i)-2.54,y-1.27,1,0.4))
# Shift the slot field + its routing right by XOFF (opens a front bay at the left
# for the power connector and bulk caps) and up by YOFF (opens a bottom margin so
# the bottom mounting holes clear the bus connectors). The power-entry cluster
# (J11/C11/C12/R1/LED1) and the LED_A net stay pinned to the front edge.
YOFF=7.0; XOFF=10.0
FRONT={"J11","C11","C12","R1","LED1"}
bpb={r:(pv if r in FRONT else pv[:2]+(pv[2]+XOFF,pv[3]+YOFF)+pv[4:]) for r,pv in bpb.items()}
wires={n:(segs if n=="LED_A" else [(a+XOFF,b+YOFF,c+XOFF,d+YOFF,ly,wd) for (a,b,c,d,ly,wd) in segs])
       for n,segs in wires.items()}
viad={n:[(vx+XOFF,vy+YOFF) for (vx,vy) in vs] for n,vs in viad.items()}
if EMIT:
    # M3 mounting holes: 3 along each long (300mm) edge at 100mm pitch (shifted
    # with the slot field by XOFF). Drill 3.2mm = M3 clearance. Board is 300 x 128:
    # XOFF front bay + end-zone cluster on the width, the YOFF lift gives the bottom
    # holes (y=5) room below the connectors; top holes (y=123) clear the cap row
    # (which moved up to y=109+YOFF off the connectors).
    bpholes=[(x+XOFF,y,3.2) for y in (5.0,123.0) for x in (40.0,140.0,240.0)]
    write_brd("backplane/p8x-backplane.brd","P8X %d-SLOT BACKPLANE REV C COMPACT"%NSLOT,bpb,bpn,wires,
              {"GND":[(2,)],"VCC":[(15,)]},300.0,128.0,viad,holes=bpholes)
    validate("backplane/p8x-backplane.brd",bpb,bpn)

# ===================== LED OUTPUT CARD (DEPRECATED) ==========================
# DEPRECATED 2026-09-18: a CAD-workflow trial, never planned to be built. Its
# file tree was moved to hardware/deprecated/led-card/ and this card no longer
# emits files (emit_files=False below) -- the netlist is kept only so CARDS
# still carries it for reference. Its I/O address $FF0C is now FREE (see
# generators/gen_memmap.py). Do NOT regenerate/place/design it.
#
# A minimal memory-mapped output card: write a byte to $FF0C and its 8 bits
# appear on 8 LEDs (write-only; no readback). Built with the shared card()
# helper so it gets the standard DIN96C edge connector, per-IC decoupling, and
# IC power-pin wiring automatically. Decode: I/O page (A8-15 all high) + A4=0
# region, port select A1-3 -> Y6 = $FF0C; latched on a write (DLD=7 -> -MEMW)
# phased by CLKB. NOTE: like the other I/O cards it does not decode A5-7, so the
# port aliases every 32 bytes within the page (fine for a scratch test card).
n={}
# value = orderable part number; logical function is in `labels` (placed text).
ic={"U1":("7430","74HCT30"),"U2":("74138","74HCT138"),"U3":("74138","74HCT138"),
 "U4":("GATES14","74HCT32"),"U5":("HEX14","74HCT14"),"U6":("74374","74HCT374")}
sm={"RL1":("RNISO8","8x330R"),"LA1":("LEDARR8","8-LED BAR"),
 "RP1":("RES","1K"),"LED3":("LED","GRN"),
 "R4":("RES","1K"),"LED4":("LED","YEL")}
led_labels={"U1":"I/O PAGE DEC","U2":"PORT DEC $FF0C","U3":"DLD DEC",
 "U4":"WRITE/CLK GATES","U5":"CLKB INVERT","U6":"LED LATCH",
 "RL1":"LED Rs","LA1":"OUTPUT LEDS","LED3":"POWER","LED4":"WRITE ACT"}
for i in range(8): N(n,"A%d"%(8+i),("U1","ABCDEFGH"[i]))   # I/O page: A8-15 -> IOPG
N(n,"IOPG",("U1","Y"),("U2","!G2A"))
for i,pn in enumerate(("A","B","C")): N(n,"A%d"%(i+1),("U2",pn))  # port select A1-3
N(n,"VCC",("U2","G1")); N(n,"A4",("U2","!G2B"))            # require A4=0 ($FF00-0F region)
N(n,"-SEL",("U2","Y6"))                                    # Y6 -> $FF0C
for i,pn in enumerate(("A","B","C")): N(n,"DLD%d"%i,("U3",pn))    # DLD decode -> -MEMW
N(n,"DLD3",("U3","!G2A")); N(n,"VCC",("U3","G1")); N(n,"GND",("U3","!G2B"))
N(n,"-MEMW",("U3","Y7"))
# latch clock: WRSEL low only on a write to our port; LCK = WRSEL OR ~CLKB so a
# clean rising edge captures D0-7 into the 74374 as the write cycle completes.
N(n,"-SEL",("U4","1A")); N(n,"-MEMW",("U4","1B"))
N(n,"WRSEL",("U4","1Y"),("U4","2A"),("LED4","K"))          # WR LED on while WRSEL low
N(n,"CLKB",("U5","1A")); N(n,"CLKBN",("U5","1Y"),("U4","2B"))
N(n,"LCK",("U4","2Y"),("U6","CLK"))
N(n,"GND",("U6","!OC"))                                    # latch outputs always enabled
for b in range(8):
    N(n,"D%d"%b,("U6","D%d"%(b+1)))
    N(n,"LP%d"%b,("U6","Q%d"%(b+1)),("RL1","A%d"%(b+1)))
    N(n,"LR%d"%b,("RL1","B%d"%(b+1)),("LA1","A%d"%(b+1)))
    N(n,"GND",("LA1","K%d"%(b+1)))
# spare gates tied off (U4 OR gates 3,4; U5 unused inverters 2-6)
N(n,"GND",("U4","3A"),("U4","3B"),("U4","4A"),("U4","4B"),
  ("U5","2A"),("U5","3A"),("U5","4A"),("U5","5A"),("U5","6A"))
N(n,"VCC",("RP1","1"),("R4","1"))
N(n,"LEDP",("RP1","2"),("LED3","A")); N(n,"GND",("LED3","K"))
N(n,"LEDWR",("R4","2"),("LED4","A"))
card("led-card","P8X LED OUTPUT CARD (DEPRECATED - test card, $FF0C now free)",ic,sm,n,
 {"D%d"%i for i in range(8)}|{"A1","A2","A3","A4"}|{"A%d"%i for i in range(8,16)}|
 {"DLD%d"%i for i in range(4)}|{"CLKB"},labels=led_labels,emit_files=False)  # DEPRECATED: emits no files

# ===================== BUS TEST CARD (USB-driven bring-up) ====================
# See hardware/bustest-card/p8x-bustest-card-design.md. A Pico drives 5 MCP23S17
# expanders (SPI) that source/sink all 59 backplane signals + 8 high-Z probes.
# DESIGN, NOT BUILT. This is the first-cut netlist; numbers are calculated.
#
# Resistor decision (2026-07-17): the MCP23S17 runs at VDD=5V, so its GPIO is
# native 5V and NO level translation is needed on the bus side. The 1k series
# networks in the design doc were contention-limiting only, and are DROPPED here
# on the bus per that reasoning. Two protections are kept because they are not
# optional: the SPI level shift (U6, because the MCP's VIH=0.8*VDD=4.0V > the
# Pico's 3.3V), and 1k series on the 8 probe lines (a slipped grabber onto a
# higher voltage is over-voltage the operator cannot design away).
n={}; bt_labels={}
# --- field -> (expander, port-pin) allocation (matches the doc block diagram) --
# GPA0..7 = pins in port A, GPB0..7 = port B. Each MCP GPIO is one atomic SPI
# write, so fields that must change together share a chip/port where possible.
alloc=[]  # (netname, Uref, portpin)
def _map(u,port,names):
    for i,nm in enumerate(names):
        if nm: alloc.append((nm,u,"%s%d"%(port,i)))
_map("U1","GPA",["D%d"%i for i in range(8)])
_map("U1","GPB",["A%d"%i for i in range(8)])
_map("U2","GPA",["A%d"%i for i in range(8,16)])
_map("U2","GPB",["DOE0","DOE1","DOE2","DOE3","DLD0","DLD1","DLD2","DLD3"])
_map("U3","GPA",["PSEL0","PSEL1","PSEL2","PINC","PDEC","CLK","CLKB","-RES"])
_map("U3","GPB",["ALUS0","ALUS1","ALUS2","ALUS3","ALUM","CIN","SH0","SH1"])
# IRQ is the bus name for B29 (wired-OR, active low); "-IRQ" here left U4.GPA6
# unjoined to J1 until 2026-10-24
_map("U4","GPA",["LDF","LDZN","SETC","CLRC","BSEL","SHCIN","IRQ",None])    # 1 spare
_map("U4","GPB",["FC","FZ","FN","FV",None,None,None,None])                 # flags in +4 spare
_map("U5","GPA",["PR%d"%i for i in range(8)])                              # probes (via 1k)
_map("U5","GPB",["SPARE%d"%i for i in range(12,20)])                       # SPARE12-19 (B4-B18 even)

ic={"U%d"%i:("MCP23S17","MCP23S17") for i in range(1,6)}
ic["U6"]=("74244","74HCT244")                                   # SPI 3.3->5 level shift
ic["U7"]=("74244","74HCT244")                                   # probe LED buffer (only one kept)
for u in range(1,6):  bt_labels["U%d"%u]="I/O EXPANDER %d"%u
bt_labels["U6"]="SPI LEVEL SHIFT"; bt_labels["U7"]="PROBE LED BUF"

# --- expander power + shared SPI + per-chip hardware address --------------------
for u in range(1,6):
    ur="U%d"%u
    N(n,"VCC",(ur,"VDD")); N(n,"GND",(ur,"VSS"))               # MCP uses VDD/VSS, not VCC/GND
    N(n,"SCK5",(ur,"SCK")); N(n,"SI5",(ur,"SI")); N(n,"SO5",(ur,"SO"))
    N(n,"CS5",(ur,"!CS")); N(n,"RST5",(ur,"!RESET"))
    # hardware address 0..4 strapped on A2:A1:A0 (all share one CS)
    for bit,pin in enumerate(("A0","A1","A2")):
        N(n, "VCC" if ((u-1)>>bit)&1 else "GND", (ur,pin))
    N(n,"GND",(ur,"!INTA"),(ur,"!INTB"))                       # interrupts unused -> park

# --- bus/probe field nets onto their allocated expander pins --------------------
for netname,u,pp in alloc:
    N(n,netname,(u,pp))

# --- SPI level shift: Pico 3.3V -> U6 (74HCT244) -> 5V to the expanders ---------
# A-side inputs from the Pico, Y-side outputs at 5V. Both enables tied low (on).
N(n,"GND",("U6","!G1"),("U6","!G2"))
N(n,"P_SCK",("U6","A1")); N(n,"SCK5",("U6","Y1"))
N(n,"P_SI", ("U6","A2")); N(n,"SI5", ("U6","Y2"))
N(n,"P_CS", ("U6","A3")); N(n,"CS5", ("U6","Y3"))
N(n,"P_RST",("U6","A4")); N(n,"RST5",("U6","Y4"))
N(n,"GND",("U6","A5"),("U6","A6"),("U6","A7"),("U6","A8"))     # spare buffers tied off
# MISO comes back 5V -> resistor divider -> Pico (3.2V). R7 top, R8 bottom.
N(n,"SO5",("R7","1")); N(n,"P_MISO",("R7","2"),("R8","1")); N(n,"GND",("R8","2"))

# --- Pico (A1): power, SPI, 8 status LEDs, 5V sense -----------------------------
N(n,"P5V",("A1","VSYS"))                                       # 5V via Schottky D1 (below)
N(n,"GND",("A1","GND"),("A1","AGND"),*[("A1",g) for g in _PICO_GND])
N(n,"P_SCK",("A1","GP2")); N(n,"P_SI",("A1","GP3")); N(n,"P_MISO",("A1","GP4"))
N(n,"P_CS",("A1","GP5")); N(n,"P_RST",("A1","GP6"))
for i in range(8): N(n,"ST%d"%i,("A1","GP%d"%(7+i)))          # status LED drives
N(n,"SENSE5",("A1","GP26"))                                    # ADC0: backplane-5V present?
# backplane 5V -> Schottky -> VSYS; and -> divider -> SENSE5
N(n,"VCC",("D1","A")); N(n,"P5V",("D1","K"))
N(n,"VCC",("R5","1")); N(n,"SENSE5",("R5","2"),("R6","1")); N(n,"GND",("R6","2"))

# --- probe LED buffer (io-card monitor pattern): tap the probe lines, ~1uA load -
# The D0-7 / A0-15 monitor arrays were CUT: they are redundant with the ASCII
# readback when stepping and only an activity blur when free-running (design doc
# §5.4). Only the probe display is kept — the immediate feedback the probe feature
# exists for. Status LEDs (below) stay: they show card STATE, not otherwise visible.
# The three 8-way limiting banks are isolated resistor NETWORKS in 16-pin DIPs
# (RNISO8D). Each is a series element with a different net on BOTH ends
# (driver->R->LED, or Pico->R->probe), so a bussed SIP-8 (one shared COM pin)
# cannot do the job -- it would short all eight legs on the common side. An
# isolated DIP-16 network is the right part: 8 resistors, one package.
#   RN1  probe-LED series   330R   (A_i = buffer out, B_i = LED anode)
#   RN2  status-LED series  330R   (A_i = Pico out,   B_i = LED anode)
#   RN3  probe series       1K     (A_i = Pico out,   B_i = header pin)
# 16 individual through-hole LEDs, each labelled: LED1-8 = probes, LED9-16 =
# status. LED anode through the limit network, cathode to GND.
def _ledbuf(u,ledbase,rn,nets8):
    N(n,"GND",(u,"!G1"),(u,"!G2"))
    for i,net in enumerate(nets8):
        d="LED%d"%(ledbase+i)
        N(n,net,(u,"A%d"%(i+1)))
        N(n,"L_%s"%net,(u,"Y%d"%(i+1)),(rn,"A%d"%(i+1)))       # buffered copy -> RN
        N(n,"LK_%s"%net,(rn,"B%d"%(i+1)),(d,"A"))              # through limit R -> LED
        N(n,"GND",(d,"K"))
_ledbuf("U7",1,"RN1",["PR%d"%i for i in range(8)])             # probes LED1-8, RN1
# status LEDs: driven straight from the Pico (no buffer), through their own limit R
for i in range(8):
    d="LED%d"%(9+i)
    N(n,"ST%d"%i,("RN2","A%d"%(i+1)))
    N(n,"STK%d"%i,("RN2","B%d"%(i+1)),(d,"A"))
    N(n,"GND",(d,"K"))

# NO bus pull-downs. They would only matter when this card is Hi-Z AND the control
# card is absent — a state that exists only during bring-up and only as a brief
# power-on transient, whose worst case is a recoverable spurious SRAM write, not
# damage. Conditioning ~40 other-card inputs from a bench instrument is the wrong
# place to solve it. The one line with teeth (a glitching CLK is what turns a
# floating word into a latched write) is handled in firmware instead: buscon.c
# drives CLK/CLKB low as its first boot action, so the only unguarded window is
# power-on-to-firmware (~tens of ms), closed by power sequencing.

# --- probe series (1k) + 2x5 header (8 probes + 2 GND) --------------------------
for i in range(8):
    N(n,"PR%d"%i,("RN3","A%d"%(i+1)))
    N(n,"PRJ%d"%i,("RN3","B%d"%(i+1)),("J2","%d"%(i+1)))      # J2 pins 1-8 = probes
N(n,"GND",("J2","9"),("J2","10"))                              # pins 9,10 = ground

sm={"A1":("PICO","RP2040"),"J2":("HDR10","PROBE"),
 "D1":("LED","SCHOTTKY"),   # placeholder 2-pin part for the power diode
 "R5":("RES","10K"),"R6":("RES","10K"),"R7":("RES","1K8"),"R8":("RES","3K3"),
 # isolated 8-resistor networks in 16-pin DIPs (RNISO8D)
 "RN1":("RNISO8D","8x330R"),      # probe-LED current limit
 "RN2":("RNISO8D","8x330R"),      # status-LED current limit
 "RN3":("RNISO8D","8x1K")}        # probe series (protection)
# individual LEDs (replaced the LPR/LST bar arrays). LED1-8 probes, LED9-16
# status. VALUE = the FUNCTION, so the silk prints what each LED means; the color
# (provisional; §10 open item) is carried as the schematic label instead.
# short silk labels: <=3 letters + optional digit, so they fit beside the LED5s.
_PRBF=["PRB%d"%i for i in range(8)]                                   # PROBE0..7
_STF=["5V","ARM","LIS","CLK","CKB","RES","ERR","USB"]  # 5V-OK ARMED LISTEN CLK CLKB -RES ERR USB-ACT
sm.update({"LED%d"%(1+i):("LED",_PRBF[i]) for i in range(8)})
sm.update({"LED%d"%(9+i):("LED",_STF[i])  for i in range(8)})

bt_labels.update({"A1":"RP2040 PICO","J2":"PROBE HEADER","D1":"5V FEED DIODE",
 "RN1":"PROBE LED Rs","RN2":"STATUS LED Rs","RN3":"PROBE SERIES 1K"})
_STCOL=["GRN","GRN","GRN","YEL","YEL","RED","RED","GRN"]
for i in range(8): bt_labels["LED%d"%(1+i)]="GRN"          # probe color (schematic note)
for i in range(8): bt_labels["LED%d"%(9+i)]=_STCOL[i]      # status color (schematic note)
# Pre-lay the 16 LEDs as two rows on the board: probes (LED1-8) on top, status
# (LED9-16) below, evenly spaced across the width. Everything else stays parked
# off-board for hand placement; this just saves arranging the LED banks in Fusion.
_LEDX=[20.0+i*17.0 for i in range(8)]        # 8 columns, span 20..139 on the 160mm width
bt_place={}
for i in range(8): bt_place["LED%d"%(1+i)]=(_LEDX[i],88.0)   # probe row
for i in range(8): bt_place["LED%d"%(9+i)]=(_LEDX[i],76.0)   # status row
card("bustest-card","P8X Bus Test Card V1.0",ic,sm,n,
 set(net for net,_u,_pp in alloc if not net.startswith("PR")),   # every bus line incl. SPARE12-19 joins J1
 labels=bt_labels,
 # de-clutter the silk: the LEDs are labelled by function (PROBE0, 5V-OK, ...) so
 # the "LEDn" refdes is noise; the lone power diode needs no "SCHOTTKY" value.
 hide_name={"LED%d"%i for i in range(1,17)},
 hide_val={"D1","J1"},          # J1: drop the "MABC96R" part-number silk
 center_title=True,
 place=bt_place)

if EMIT: print("ALL 9 BOARDS GENERATED")
