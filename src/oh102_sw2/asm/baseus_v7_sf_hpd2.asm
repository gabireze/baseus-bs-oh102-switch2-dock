; =============================================================================
; Baseus BS-OH102 (VIA Labs VL103 FW 138.81.2.38) — V7-SF-HPD2 (Switch 2 23.6.0)
; =============================================================================
; Hardware-validated on Nintendo Switch 2 (system 23.6.0) + Samsung 4K HDR TV:
;   - 4K (2160p) @ 60 Hz HDR10 (normal colors on stock Realtek 'Dp1.4' FW 2.0)
;   - HDMI audio + controller support + Sleep/Wake HPD recovery
;   - 100% deterministic attach via s2_policy (0x18FB -> 0x7D60)
;   - Clean HPD Low (0x1A) in DP Status Update (0x0F46 -> 0x7DC0) in Source+PD3
;   - 300 ms HPD-enable gate guard (XDATA[0x0070].7) in sw2_wake_hpd_pump (0x7630)
;   - 15.0 V >= 2.60 A Fixed-PDO 5.0 W hub power reserve (0x2FCC/0x2FD3 -> 0x7B40)
;   - Bus-powered Sink mode (PC/Mac without PD charger) stays 100% stock 2109:0103
;
; Target stock image (user-supplied, never redistributed):
;   SHA-256:    fedf2a43c9cf8b8dfbad6e773d9af59e6a5ff7417d53ce0b260d94f615e8fd56
;   CRC-16/USB: 0x6111
; Deterministic V7-SF-HPD2 output:
;   SHA-256:    e63a41098d4816861c081642dab45673d07e6f16e655c8844e3ff358982a474d
;   CRC-16/USB: 0x2076
;
; Private session state:
;   IRAM 0x5C (0 refs in stock): bit 1 (0x02) = NINTENDO_MODE
;   XDATA 0x2BE0 = SLEEP_HPD_LOW, 0x2BE1 = SLEEP_POLL_CNT, 0x2BE2 = SLEEP_WAKE_PEND
; =============================================================================

; -----------------------------------------------------------------------------
; 0x7000: Source Data Router Hook (replaces 4 bytes at 0x5B3A: e5 2c 24 de)
; -----------------------------------------------------------------------------
.org 0x7000
source_router:
    push 0x82
    push 0x83
    push 0x00
    push 0x01
    push 0x02
    push 0x03
    push 0x04
    push 0x05
    push 0x06
    push 0x07
    push 0xa8
    clr 0xaf                ; mask IRQs during bounded validation
    mov a, 0xd0
    anl a, #0x18
    jnz router_fallback     ; require register bank 0
    mov a, 0x42
    cjne a, #0x1d, router_fallback
    mov a, 0x43
    cjne a, #0x17, router_fallback
    mov a, 0x4b
    jnb 0xe4, router_fallback       ; RX pending bit 4 must be set
    mov a, 0x2c
    cjne a, #0x2f, check_non_vdm_data

    ; V7-Diag-SW2: bypass pre-DR_SWAP probe, handle post-DR_SWAP Source+UFP directly
    mov a, 0x36
    anl a, #0x03
    sjmp check_nintendo_ufp

check_non_vdm_data:
    ljmp router_fallback

check_nintendo_ufp:
    ; Branch (B): Post-DR_SWAP Source+UFP (0x36 & 3 == 1) in PD3 (bit 0x03 == 1)
    cjne a, #0x01, router_fallback
    jnb 0x03, router_fallback
    jb 0x39, router_fallback        ; Baseus PR_Swap/Busy guard (NOT bit 0x38 which is DP Active!)
    lcall validate_nintendo_vdm
    mov a, r7
    jz router_fallback

    ; Check TX / native priority guards (adapted to Baseus 0x4B / 0x4C / 0x28D1)
    mov a, 0x4b
    anl a, #0x86
    jnz router_defer
    mov a, 0x4c
    jb 0xe1, router_defer
    mov dptr, #0x28d1
    movx a, @dptr
    jnb 0xe0, router_defer

    ; Freeze PD VDM header context in bank0 R4/R5 before unmasking IRQs
    mov r4, #0x4f
    jnb 0x03, rev_ready
    mov r4, #0x8f
rev_ready:
    mov a, r2
    swap a
    orl a, #0x01            ; Source power role bit
    mov r5, a
    anl 0x4b, #0xef         ; claim RX pending
    pop 0xa8
    lcall build_reply
    ljmp finish_reply

router_fallback:
    pop 0xa8
    pop 0x07
    pop 0x06
    pop 0x05
    pop 0x04
    pop 0x03
    pop 0x02
    pop 0x01
    pop 0x00
    pop 0x83
    pop 0x82
    ; Replay exact 4 replaced bytes from 0x5B3A..0x5B3D and resume at 0x5B3E
    mov a, 0x2c
    add a, #0xde
    ljmp 0x5b3e

router_defer:
    pop 0xa8
    ljmp restore_context

; -----------------------------------------------------------------------------
; 0x70D0: Handle Pre-DR_SWAP Discover Identity Response (Source+DFP)
; Expects IRQs masked (EA=0, pushed on stack). Consumes ACK/NAK/BUSY for FF00.
; -----------------------------------------------------------------------------
.org 0x70d0
handle_probe_rx:
    ; Verify this VDM is a Discover Identity response (cmd=1, cmd_type!=0, SVDM, SVID=0xFF00)
    mov dptr, #0x28d3
    movx a, @dptr
    mov r0, a               ; byte0: [7:6]=cmd_type, [4:0]=cmd
    anl a, #0x1f
    cjne a, #0x01, probe_not_ours
    mov a, r0
    anl a, #0xc0
    jz probe_not_ours       ; cmd_type == 0 is REQ (not a response!)
    inc dptr                ; 0x28D4
    movx a, @dptr
    jnb 0xe7, probe_not_ours        ; must be Structured VDM (bit 7 = 1)
    inc dptr                ; 0x28D5
    movx a, @dptr
    jnz probe_not_ours      ; SVID low byte == 0x00
    inc dptr                ; 0x28D6
    movx a, @dptr
    cjne a, #0xff, probe_not_ours   ; SVID high byte == 0xFF

    ; Confirmed: this is the partner's response to our Discover Identity REQ!
    anl 0x4b, #0xef         ; consume RX pending
    orl 0x5c, #0x08         ; PROBE_DONE = 1
    ; Shorten @0x86 DR_SWAP delay to 8 ms (matches ANTANK S3 Max timing)
    mov r0, #0x86
    mov @r0, #0x00
    inc r0
    mov @r0, #0x08

    ; Check if ACK (0x41) with NDO >= 4 and VID=0x057E, PID=0x2060
    mov dptr, #0x28d3
    movx a, @dptr
    cjne a, #0x41, probe_non_sw2    ; must be ACK(01) + Discover Identity(01)
    mov a, 0x2b
    clr c
    subb a, #0x04
    jc probe_non_sw2        ; need >= 4 VDOs (Header + ID + Cert + Product)

    ; ID Header VDO at 0x28D7..0x28DA -> VID (LE) at 0x28D7..0x28D8 == 7E 05
    mov dptr, #0x28d7
    movx a, @dptr
    cjne a, #0x7e, probe_non_sw2
    inc dptr
    movx a, @dptr
    cjne a, #0x05, probe_non_sw2

    ; Product VDO at 0x28DF..0x28E2 -> PID (LE) at 0x28E1..0x28E2 == 60 20
    mov dptr, #0x28e1
    movx a, @dptr
    cjne a, #0x60, probe_non_sw2
    inc dptr
    movx a, @dptr
    cjne a, #0x20, probe_non_sw2

    ; === MATCH: Nintendo Switch 2 (057E:2060) confirmed! ===
    ; Plan B: 15.0 V / 2.67 A was already advertised on the initial Source_Capabilities.
    ; Do NOT queue 0x2BEB=0x21 re-offer; proceed directly to DR_SWAP.
    orl 0x5c, #0x01         ; SW2_CONFIRMED = 1

probe_non_sw2:
    pop 0xa8
    lcall restore_sink_tx_ok        ; sets 0x2A68 bit5 + calls 0x69E8 -> Rp SinkTxOK
    ljmp restore_context

probe_not_ours:
    ; Partner sent its own VDM (e.g. Discover Identity REQ or other SVID) during probe.
    ; Conclude probe cleanly and let stock handler reply normally.
probe_cancel_to_stock:
    orl 0x5c, #0x08
    lcall restore_sink_tx_ok
    ljmp router_fallback

; -----------------------------------------------------------------------------
; 0x7160: Nintendo 057E VDM Validator (Stages 1, 5, 6)
; -----------------------------------------------------------------------------
.org 0x7160
validate_nintendo_vdm:
    mov r7, #0x00
    mov r6, 0x2b
    mov dptr, #0x28d3
    movx a, @dptr
    mov r0, a
    inc dptr
    movx a, @dptr
    mov r1, a
    inc dptr
    movx a, @dptr
    cjne a, #0x7e, val_ret
    inc dptr
    movx a, @dptr
    cjne a, #0x05, val_ret
    mov a, r1
    jb 0xe7, val_structured
    ljmp proprietary_validate
val_structured:
    ljmp structured_validate
val_ret:
    ret

.org 0x71a0
structured_validate:
    mov a, r6
    cjne a, #0x01, s_reject
    mov a, r0
    anl a, #0xe0
    jnz s_reject
    mov a, r1
    anl a, #0xf8
    cjne a, #0x80, s_v2
    sjmp s_ver_ok
s_v2:
    cjne a, #0xa0, s_v21
    sjmp s_ver_ok
s_v21:
    cjne a, #0xa8, s_reject
s_ver_ok:
    mov r3, #0x01
    mov a, r0
    cjne a, #0x03, s_not_modes
    mov a, r1
    anl a, #0x07
    jnz s_reject
    mov r2, #0x02
    sjmp s_accept
s_not_modes:
    cjne a, #0x04, s_not_enter
    sjmp s_pos
s_not_enter:
    cjne a, #0x05, s_reject
s_pos:
    mov a, r1
    anl a, #0x07
    cjne a, #0x01, s_reject
    mov r2, #0x01
s_accept:
    mov r7, #0x01
    ret
s_reject:
    mov r7, #0x00
    ret

.org 0x7210
proprietary_validate:
    mov a, 0x5c
    jnb 0xe1, p_reject      ; bit 1 = NINTENDO_MODE must be set
    mov a, r0
    cjne a, #0x01, p_reject
    mov a, r1
    jnz p_reject
    mov a, r6
    clr c
    subb a, #0x02
    jc p_reject
    mov a, r6
    clr c
    subb a, #0x06
    jnc p_reject
    inc dptr
    movx a, @dptr
    mov r0, a
    inc dptr
    movx a, @dptr
    mov r1, a
    inc dptr
    movx a, @dptr
    jnz p_reject
    inc dptr
    movx a, @dptr
    jnz p_reject
    mov r3, #0x00
    ljmp proprietary_command
p_reject:
    mov r7, #0x00
    ret

; Combined Stage 1 + Stage 5 (query 02) + Stage 6 (queries 04 & 06) classifier
.org 0x7280
proprietary_command:
    mov a, r1
    jz low_cmd
    cjne a, #0x01, cmd_reject
    mov a, r0
    cjne a, #0x31, cmd_reject
    sjmp expect3
low_cmd:
    mov a, r0
    cjne a, #0x04, not04
    sjmp expect2_ndo6
not04:
    cjne a, #0x06, not06
    sjmp expect2_ndo6
not06:
    cjne a, #0x02, not02
    sjmp expect2
not02:
    cjne a, #0x20, not20
    sjmp expect2
not20:
    cjne a, #0x01, not01
    sjmp expect2
not01:
    cjne a, #0x29, not29
    mov a, r6
    cjne a, #0x05, cmd_reject
    sjmp echo_accept
not29:
    cjne a, #0x44, not44
    sjmp expect3
not44:
    cjne a, #0x41, not41
    sjmp expect3
not41:
    cjne a, #0x49, not49
    sjmp expect3
not49:
    cjne a, #0x23, not23
    sjmp expect3
not23:
    cjne a, #0x51, cmd_reject
    mov a, r6
    cjne a, #0x03, cmd_reject
    mov dptr, #0x28db
    mov r2, #0x04
arg_zero:
    movx a, @dptr
    jnz cmd_reject
    inc dptr
    djnz r2, arg_zero
    sjmp echo_accept
expect3:
    mov a, r6
    cjne a, #0x03, cmd_reject
echo_accept:
    mov r2, #0x02
    mov r7, #0x01
    ret
expect2:
    mov a, r6
    cjne a, #0x02, cmd_reject
    mov r2, #0x03
    mov r7, #0x01
    ret
expect2_ndo6:
    mov a, r6
    cjne a, #0x02, cmd_reject
    mov r2, #0x06
    mov r7, #0x01
    ret
cmd_reject:
    mov r7, #0x00
    ret

; -----------------------------------------------------------------------------
; 0x7400: Build Nintendo VDM Reply (Stages 1, 5, 6)
; -----------------------------------------------------------------------------
.org 0x7400
build_reply:
    mov r7, #30
    mov dptr, #0x1020
    clr a
clear_tx:
    movx @dptr, a
    inc dptr
    djnz r7, clear_tx
    mov dptr, #0x1020
    mov a, r4
    movx @dptr, a
    inc dptr
    mov a, r5
    movx @dptr, a
    inc dptr
    mov a, r3
    jz build_prop
    ; Structured VDM ACK (Discover Modes / Enter Mode / Exit Mode)
    mov a, r0
    orl a, #0x40
    movx @dptr, a
    inc dptr
    mov a, r1
    movx @dptr, a
    inc dptr
    mov a, #0x7e
    movx @dptr, a
    inc dptr
    mov a, #0x05
    movx @dptr, a
    ret
build_prop:
    mov a, #0x41
    movx @dptr, a
    inc dptr
    clr a
    movx @dptr, a
    inc dptr
    mov a, #0x7e
    movx @dptr, a
    inc dptr
    mov a, #0x05
    movx @dptr, a
    inc dptr
    mov a, r0
    movx @dptr, a
    inc dptr
    mov a, r1
    movx @dptr, a
    mov a, r1
    jnz build_done
    ; Query 01 -> 03 05 01 03
    mov a, r0
    cjne a, #0x01, check_q02
    mov dptr, #0x102a
    mov a, #0x03
    movx @dptr, a
    inc dptr
    mov a, #0x05
    movx @dptr, a
    inc dptr
    mov a, #0x01
    movx @dptr, a
    inc dptr
    mov a, #0x03
    movx @dptr, a
    ret
check_q02:
    ; Query 02 -> 6E 00 03 00 (Stage 5)
    cjne a, #0x02, check_q04
    mov dptr, #0x102a
    mov a, #0x6e
    movx @dptr, a
    inc dptr
    clr a
    movx @dptr, a
    inc dptr
    mov a, #0x03
    movx @dptr, a
    inc dptr
    clr a
    movx @dptr, a
    ret
check_q04:
    ; Query 04 / 06 -> 16-byte version table at 0x7D40 / 0x7D50 (Stage 6)
    cjne a, #0x04, check_q06
    mov r6, #0x00
    sjmp copy_ver
check_q06:
    cjne a, #0x06, build_done
    mov r6, #0x10
copy_ver:
    mov r7, #0x00
copy_ver_loop:
    mov dptr, #0x7d40
    mov a, r7
    add a, r6
    movc a, @a+dptr
    mov r2, a
    mov a, r7
    add a, #0x2a
    mov 0x82, a
    clr a
    addc a, #0x10
    mov 0x83, a
    mov a, r2
    movx @dptr, a
    inc r7
    cjne r7, #16, copy_ver_loop
build_done:
    ret

; -----------------------------------------------------------------------------
; 0x7500: Finish Nintendo Reply (Baseus TX trigger 0x632C, CLR 0x40!)
; -----------------------------------------------------------------------------
.org 0x7500
finish_reply:
    push 0xa8
    clr 0xaf
    mov a, 0x4b
    anl a, #0x96            ; abort if fresh RX or native error
    jnz finish_abort
    mov a, 0x4c
    jb 0xe1, finish_abort
    push 0x00
    push 0x01
    clr 0x40                ; Baseus SOP control bit (NOT 0x42!)
    lcall 0x632c            ; Baseus stock TX trigger
    pop 0x01
    pop 0x00
    mov a, r3
    jnz finish_struct
    lcall sw2_sleep_hook    ; Proprietary Nintendo cmd: handle 0x23(1)/(0) & 0x20 sleep/wake HPD
    sjmp finish_state
finish_struct:
    mov a, r0
    cjne a, #0x04, finish_not_enter
    orl 0x5c, #0x02         ; NINTENDO_MODE = 1
    sjmp finish_state
finish_not_enter:
    cjne a, #0x05, finish_state
    anl 0x5c, #0xfd         ; NINTENDO_MODE = 0
finish_state:
    mov 0x43, #0x72
    mov 0x42, #0x78
finish_abort:
    pop 0xa8
restore_context:
    pop 0x07
    pop 0x06
    pop 0x05
    pop 0x04
    pop 0x03
    pop 0x02
    pop 0x01
    pop 0x00
    pop 0x83
    pop 0x82
    ret

; -----------------------------------------------------------------------------
; 0x7550: Switch 2 Sleep/Wake HPD Hook (called with EA=0 after TX in finish_reply)
; -----------------------------------------------------------------------------
.org 0x7550
sw2_sleep_hook:
    mov a, r1
    jnz sw2_early_ret
    mov a, r0
    cjne a, #0x23, sw2_chk_poll20
    mov dptr, #0x28dc
    movx a, @dptr
    jnz sw2_early_ret
    inc dptr
    movx a, @dptr
    jnz sw2_early_ret
    inc dptr
    movx a, @dptr
    jnz sw2_early_ret
    mov dptr, #0x28db
    movx a, @dptr
    jz sw2_cmd23_wake
    cjne a, #0x01, sw2_early_ret
    ; === 0x23(1): Sleep / Blank DP -> drop HPD Low ===
    mov dptr, #0x2944       ; DP_STATE
    movx a, @dptr
    jnb 0xe7, sw2_early_ret ; already low
    anl a, #0x7f
    movx @dptr, a
    mov dptr, #0x2945       ; DP_STATE2 (clear IRQ_HPD)
    movx a, @dptr
    anl a, #0xfe
    movx @dptr, a
    mov a, #0x01
    mov dptr, #0x294a       ; HPD_CODE = 1 (Low)
    movx @dptr, a
    mov dptr, #0x2949       ; HPD_PREV = 1 (Low)
    movx @dptr, a
    mov dptr, #0x2be0       ; SLEEP_HPD_LOW = 1
    movx @dptr, a
    inc dptr                ; 0x2BE1: SLEEP_POLL_CNT = 0
    clr a
    movx @dptr, a
    inc dptr                ; 0x2BE2: SLEEP_WAKE_PEND = 0
    movx @dptr, a
    setb 0x25               ; ensure 0x144E permits immediate Attention
    setb 0x1b               ; Baseus HPD Attention pending -> 0x2BEB = 0xAF (0x1A)
sw2_early_ret:
    ret
sw2_cmd23_wake:
    ; 0x23(0) arrives on initial dock, hot replug, AND unlock from sleep.
    clr a
    mov dptr, #0x2be0       ; SLEEP_HPD_LOW = 0
    movx @dptr, a
    inc dptr                ; 0x2BE1: SLEEP_POLL_CNT = 0
    movx @dptr, a
    mov a, #0x01
    inc dptr                ; 0x2BE2: SLEEP_WAKE_PEND = 1 (fires 0x9A once 0x0070.7 & bit25 ready)
    movx @dptr, a
    ; If HPD was ALREADY High and 0x0070.7 == 1 (e.g. plugged while locked, now unlocking),
    ; send 0x1A (Low) first so stock 0x2A5C/bit-0x25 debounce gives a clean 0x1A -> 0x9A edge!
    mov dptr, #0x0070
    movx a, @dptr
    jnb 0xe7, sw2_wake_ret  ; t < 300 ms: DP Status Update already sent 0x1A; just wait for 0x9A!
    mov dptr, #0x2944
    movx a, @dptr
    jnb 0xe7, sw2_wake_ret  ; already Low (e.g. after 0x23(1)): pump sends 0x9A directly!
    anl a, #0x7f            ; drop HPD Low -> 0x1A
    movx @dptr, a
    mov dptr, #0x2945
    movx a, @dptr
    anl a, #0xfe
    movx @dptr, a
    mov a, #0x01
    mov dptr, #0x294a
    movx @dptr, a
    mov dptr, #0x2949
    movx @dptr, a
    setb 0x25
    setb 0x1b               ; emit 0x1A (Low) now; 0x0F05 clears bit25 -> ~100ms later pump emits 0x9A!
sw2_wake_ret:
    ret
sw2_chk_poll20:
    cjne a, #0x20, sw2_sleep_ret
    mov dptr, #0x2be0
    movx a, @dptr
    jz sw2_sleep_ret
    inc dptr                ; 0x2BE1: SLEEP_POLL_CNT
    movx a, @dptr
    inc a
    movx @dptr, a
    cjne a, #0x03, sw2_sleep_ret
sw2_schedule_wake:
    clr a
    mov dptr, #0x2be0       ; SLEEP_HPD_LOW = 0
    movx @dptr, a
    inc dptr                ; 0x2BE1: SLEEP_POLL_CNT = 0
    movx @dptr, a
    mov dptr, #0x2944       ; DP_STATE
    movx a, @dptr
    jb 0xe7, sw2_sleep_ret
    mov a, #0x01
    mov dptr, #0x2be2       ; SLEEP_WAKE_PEND = 1
    movx @dptr, a
sw2_sleep_ret:
    ret

; -----------------------------------------------------------------------------
; 0x7610: Src_Ready Wake HPD Pump
; -----------------------------------------------------------------------------
.org 0x7630
sw2_wake_hpd_pump:
    mov dptr, #0x2be2       ; SLEEP_WAKE_PEND
    movx a, @dptr
    jz sw2_pump_ret
    jnb 0x38, sw2_pump_ret  ; wait until DP Configure has activated DP (bit 0x38 == 1)
    jnb 0x25, sw2_pump_ret  ; wait until stock ~100ms Attention debounce (bit 0x25 == 1) finishes!
    jb 0x1b, sw2_pump_ret   ; wait until any prior Attention clears bit 0x1B
    mov dptr, #0x0070       ; CRITICAL: wait until t >= 300ms (0x19AB sets 0x0070.7 = 1)!
    movx a, @dptr
    jnb 0xe7, sw2_pump_ret  ; otherwise 0x1457 clears bit 0x1B and drops DP Attention 0x9A!
    mov dptr, #0x2beb       ; wait until TX queue idle
    movx a, @dptr
    jnz sw2_pump_ret
    clr a
    mov dptr, #0x2be2       ; consume SLEEP_WAKE_PEND
    movx @dptr, a
    mov dptr, #0x2944       ; DP_STATE
    movx a, @dptr
    orl a, #0x80            ; HPD High (0x9A)
    movx @dptr, a
    mov a, #0x02
    mov dptr, #0x294a       ; HPD_CODE = 2 (High)
    movx @dptr, a
    mov dptr, #0x2949       ; HPD_PREV = 2 (High)
    movx @dptr, a
    setb 0x21               ; Baseus HPD High flag
    setb 0x1b               ; GUARANTEED to pass 0x1457 -> queues 0x2BEB=0xAF (DP Attention 0x9A)!
sw2_pump_ret:
    ret

; -----------------------------------------------------------------------------
; 0x7650: Clear all private state (IRAM 0x5C + XDATA 0x2BE0..0x2BE2)
; -----------------------------------------------------------------------------
.org 0x7680
clear_priv_state:
    clr a
    mov 0x5c, a
    mov dptr, #0x2be0
    movx @dptr, a
    inc dptr
    movx @dptr, a
    inc dptr
    movx @dptr, a
    ret

; -----------------------------------------------------------------------------
; 0x7700: Pre-DR_SWAP Discover Identity Probe Hook (replaces 4B at 0x13C3)
; -----------------------------------------------------------------------------
.org 0x7700
pre_dr_swap_hook:
    lcall sw2_wake_hpd_pump
    mov dptr, #0x2a39
    movx a, @dptr
    cjne a, #0x01, probe_skip_near
    ljmp 0x13ca             ; exact stock Baseus DR_SWAP timer & queue!
probe_normal:
    mov dptr, #0x2a39
    movx a, @dptr
    cjne a, #0x01, probe_skip_near
    ; If PROBE_DONE (0x08) is already set, execute exact stock DR_SWAP scheduling!
    mov a, 0x5c
    jb 0xe3, stock_dr_swap_wait
    ; Only probe while Source+DFP (0x36 & 0x03 == 3), idle (0x42 == 0x1D), no queued cmd
    mov a, 0x36
    anl a, #0x03
    cjne a, #0x03, stock_dr_swap_wait
    mov a, 0x42
    cjne a, #0x1d, probe_skip_near
    mov dptr, #0x2beb
    movx a, @dptr
    jnz probe_skip_near

    ; Check if PROBE_SENT (0x04) already set -> wait for 35 ms timeout on @0x86
    mov a, 0x5c
    jb 0xe2, check_probe_timeout

    ; Verify TX ready (XDATA[0x28D1] bit 0 == 1) and no pending RX (0x4B bit 4 == 0)
    mov dptr, #0x28d1
    movx a, @dptr
    jnb 0xe0, probe_skip_near
    mov a, 0x4b
    jnb 0xe4, start_probe_tx
probe_skip_near:
    ljmp 0x13d8
start_probe_tx:
    ; No PD3 collision avoidance under PD2. Keep original scheduling.
    jb 0x03, probe_pd3
    ljmp stock_dr_swap_wait
probe_pd3:

    ; === Initiate Discover Identity REQ (SOP, DFP, SVID=0xFF00, cmd=1, REQ=0, NDO=1) ===
    lcall 0x34aa            ; MUST set XDATA[0x2A68] bit 7 so 0x691F asserts SinkTxNG + 18 ms!
    mov r7, #0x01
    lcall 0x691f            ; PD3 SinkTxNG (0x0006) + 18 ms tSinkTx
    lcall arb_check
    jnz arb_cancel
    clr 0x24                ; ensure 0x553B uses 0x14..0x15 (0xFF00), not stale RX SVID
    lcall 0x33b8            ; load SVID 0xFF00 into 0x14..0x17, A=0
    mov 0x18, a             ; Object Position = 0
    mov r3, #0x01           ; SVDM Cmd = Discover Identity (1)
    mov r5, #0x00           ; SVDM CmdType = REQ (0)
    mov r7, #0x01           ; NDO = 1
    lcall 0x553b            ; Baseus DFP-aware VDM header builder -> 0x1020..0x1025
    lcall arb_check
    jnz arb_cancel
    lcall probe_commit
    jz probe_arm
    cjne a, #1, probe_defer
    sjmp arb_cancel
probe_defer:
    ljmp deferred_ready
probe_arm:
    ; Arm 35 ms timeout in @0x86 (polled by 0x1587)
    mov r0, #0x86
    mov @r0, #0x00
    inc r0
    mov @r0, #0x23
    ljmp 0x13d8

arb_cancel:
    ljmp arb_fallback
check_probe_timeout:
    lcall 0x1587            ; returns non-zero when @0x86 == 0
    jz probe_skip_to_13d8
    ; Timed out (35 ms, silent partner) -> mark PROBE_DONE, keep SW2_CONFIRMED=0, restore SinkTxOK
    orl 0x5c, #0x08
    lcall restore_sink_tx_ok
    ; Fall through immediately to stock DR_SWAP queue
    lcall 0x34aa
    mov dptr, #0x2beb
    mov a, #0x09
    movx @dptr, a
    ljmp 0x13d8

stock_dr_swap_wait:
    ; Wait for queued re-offer (0x2BEB != 0) to complete before queuing DR_SWAP!
    mov dptr, #0x2beb
    movx a, @dptr
    jnz probe_skip_to_13d8
    ; If Switch 2 already confirmed & re-offer completed, skip extra 600 ms wait
    mov a, 0x5c
    jb 0xe0, queue_dr_swap_now
    lcall 0x1587
    jz probe_skip_to_13d8
queue_dr_swap_now:
    lcall 0x34aa
    mov dptr, #0x2beb
    mov a, #0x09
    movx @dptr, a
probe_skip_to_13d8:
    ljmp 0x13d8

; Helper: MUST set XDATA[0x2A68] bit 5 (0x20) before calling 0x69E8 so HW restores Rp SinkTxOK!
.org 0x77d0
restore_sink_tx_ok:
    mov dptr, #0x2a68
    movx a, @dptr
    orl a, #0x20
    movx @dptr, a
    mov r7, #0x01
    ljmp 0x69e8

; -----------------------------------------------------------------------------
; 0x7A00: Reset & Boot Veneers (clear IRAM 0x5C + XDATA 0x2BE0..0x2BE2)
; -----------------------------------------------------------------------------
.org 0x7a00
reset_veneer:
    lcall clear_priv_state
    clr a
    mov dptr, #0x2a28       ; exact 4 replaced bytes from 0x5867
    ljmp 0x586b

.org 0x7a10
boot_veneer:
    lcall clear_priv_state
    ljmp 0x1599             ; exact replaced target from 0x5ABA

; -----------------------------------------------------------------------------
; 0x7A20: Unified Control Message Probe Guard (replaces LJMP 0x4737 at 0x1376)
; Only active when Source+DFP (0x36 & 3 == 3), Source Ready (0x42 == 0x1D),
; and PROBE_SENT && !PROBE_DONE ((0x5C & 0x0C) == 0x04).
; Outside that window, jumps immediately to stock 0x4737 with zero side effects.
; -----------------------------------------------------------------------------
.org 0x7a20
ctrl_probe_hook:
    mov a, 0x5c
    anl a, #0x0c
    cjne a, #0x04, ctrl_stock
    mov a, 0x42
    cjne a, #0x1d, ctrl_stock
    mov a, 0x36
    anl a, #0x03
    cjne a, #0x03, ctrl_stock
    ; Active probe window: inspect incoming PD control message type in IRAM 0x2C
    mov a, 0x2c
    cjne a, #0x10, ctrl_chk_reject  ; Not_Supported (0x10)
    sjmp ctrl_fast_abort
ctrl_chk_reject:
    cjne a, #0x04, ctrl_chk_wait    ; Reject (0x04)
    sjmp ctrl_fast_abort
ctrl_chk_wait:
    cjne a, #0x0c, ctrl_chk_init    ; Wait (0x0C)
ctrl_fast_abort:
    ; Consume RX, conclude probe cleanly, restore SinkTxOK, fast-track DR_SWAP (1 ms)
    anl 0x4b, #0xef
    orl 0x5c, #0x08
    mov r0, #0x86
    mov @r0, #0x00
    inc r0
    mov @r0, #0x01
    lcall restore_sink_tx_ok
    ljmp 0x484e             ; stock Not_Supported epilogue (0x1070 |= 0x80; RET)
ctrl_chk_init:
    ; Partner initiated Get_Source_Cap (0x07), DR_SWAP (0x09), or PR_SWAP (0x0A):
    ; conclude probe and restore SinkTxOK before letting stock 0x4737 handle it.
    cjne a, #0x07, ctrl_chk_dr
    sjmp ctrl_conclude_stock
ctrl_chk_dr:
    cjne a, #0x09, ctrl_chk_pr
    sjmp ctrl_conclude_stock
ctrl_chk_pr:
    cjne a, #0x0a, ctrl_stock
ctrl_conclude_stock:
    orl 0x5c, #0x08
    lcall restore_sink_tx_ok
ctrl_stock:
    ljmp 0x4737

; -----------------------------------------------------------------------------
; 0x7B40: Plan-B Immediate 15V (>= 2.60A) Power Floor / 5W Reserve Hook
; Applies ONLY to Fixed 15.0V (0x012C) with current >= 2.60A (0x0104):
;   - cur >= 2.94A (incl. 3.00A Dell/GaN) -> 5.0W (0x0032) -> 15V/2.67A (40.05W)
;   - 2.60A <= cur <= 2.93A (incl. Switch 1 OEM 15V/2.60A) -> >= 15.0V / 2.60A
; All other PDOs (5V, 9V, 20V, <2.60A 15V, PPS/APDO) remain 100% stock.
; -----------------------------------------------------------------------------
.org 0x7b40
power_15v_hook:
    push 0x82
    push 0x83
    push 0xf0
    push 0x13
    push 0x14
    push 0x00                       ; save R0 (restored BEFORE lcall 0x2887!)
    mov a, 0x67
    clr c
    subb a, #0x07
    jnc power_do_call               ; bounds guard
    mov a, 0x67
    mov 0xf0, #0x07
    mul ab
    add a, #0x68
    mov 0x82, a
    clr a
    addc a, #0x28
    mov 0x83, a
    movx a, @dptr
    anl a, #0xc0                    ; Fixed PDO (0x00) only
    jnz power_do_call
    inc dptr
    inc dptr
    inc dptr                        ; +3: Voltage hi (50 mV units)
    movx a, @dptr
    cjne a, #0x01, power_do_call
    inc dptr                        ; +4: Voltage lo (0x012C = 300 = 15.0V)
    movx a, @dptr
    cjne a, #0x2c, power_do_call
    inc dptr                        ; +5: Current hi (10 mA units)
    movx a, @dptr
    mov r0, a
    inc dptr                        ; +6: Current lo
    movx a, @dptr
    clr c
    subb a, #0x04
    mov 0xf0, a
    mov a, r0
    subb a, #0x01
    jc power_do_call                ; < 2.60 A -> 100% stock!
    jnz power_set_5w
    mov a, 0xf0
    clr c
    subb a, #0x22
    jnc power_set_5w
    mov a, 0xf0
    mov 0xf0, #0x03
    mul ab
    clr c
    rrc a
    mov 0x13, #0x00
    mov 0x14, a
    sjmp power_do_call
power_set_5w:
    mov 0x13, #0x00
    mov 0x14, #0x32
power_do_call:
    pop 0x00
    lcall 0x2887                    ; returns quotient in R6:R7, remainder in R4:R5
    pop 0x14
    pop 0x13
    pop 0xf0
    pop 0x83
    pop 0x82
    ret

; -----------------------------------------------------------------------------
; 0x7C40: Conditional PD3 Discover Identity Hook (replaces 5B at 0x0C99)
; -----------------------------------------------------------------------------
.org 0x7c40
identity_hook:
    mov a, 0x36
    jnb 0xe0, id_stock      ; console-powered (Sink / no charger) -> 100% stock!
    jnb 0x03, id_stock      ; PD2 -> stock Baseus
    mov r7, #0x06           ; PD3 Switch 2 official dock identity (6 VDOs)
    lcall 0x553b
    mov r0, #0x00
id_copy_loop:
    mov dptr, #0x7d00
    mov a, r0
    movc a, @a+dptr
    mov r7, a
    mov a, r0
    add a, #0x26
    mov 0x82, a
    clr a
    addc a, #0x10
    mov 0x83, a
    mov a, r7
    movx @dptr, a
    inc r0
    cjne r0, #20, id_copy_loop
    ljmp 0x0ced             ; stock Baseus RX check + TX trigger 0x632C
id_stock:
    mov r7, #0x05
    lcall 0x553b
    ljmp 0x0c9e             ; exact stock Baseus identity copy & VID/PID reads

; -----------------------------------------------------------------------------
; 0x7CA0: Conditional Discover SVIDs Hook (replaces 5B at 0x0D19)
; -----------------------------------------------------------------------------
.org 0x7ca0
svid_hook:
    mov a, 0x36
    jnb 0xe0, svid_stock    ; console-powered (Sink / no charger) -> 100% stock!
    jnb 0x03, svid_stock    ; PD2 -> stock FF01 only!
    mov r7, #0x03           ; Switch 2: VDM Header + (057E, FF01) + zero terminator
    lcall 0x553b
    mov r0, #0x00
svid_copy_loop:
    mov dptr, #0x7d20
    mov a, r0
    movc a, @a+dptr
    mov r7, a
    mov a, r0
    add a, #0x26
    mov 0x82, a
    clr a
    addc a, #0x10
    mov 0x83, a
    mov a, r7
    movx @dptr, a
    inc r0
    cjne r0, #8, svid_copy_loop
    ljmp 0x0d73             ; stock Baseus RX check + TX trigger 0x632C
svid_stock:
    mov r7, #0x02
    lcall 0x553b
    ljmp 0x0d1e             ; exact stock Baseus FF01-only SVID copy

; -----------------------------------------------------------------------------
; 0x7D00..0x7D5F: Constant Data Tables
; -----------------------------------------------------------------------------
.org 0x7d00
official_pd3_identity:
    ; IDHeader=0x5460057E, Cert=0, Product=0x20620000, UFP=0x65000031, Trailing=0
    .db 0x7e, 0x05, 0x60, 0x54, 0x00, 0x00, 0x00, 0x00
    .db 0x00, 0x00, 0x62, 0x20, 0x31, 0x00, 0x00, 0x65
    .db 0x00, 0x00, 0x00, 0x00

.org 0x7d20
sw2_svid_table:
    ; SVID0=0x057E (Nintendo), SVID1=0xFF01 (DisplayPort), Terminator=0x00000000
    .db 0x7e, 0x05, 0x01, 0xff, 0x00, 0x00, 0x00, 0x00

.org 0x7d40
reply04_table:
    .db 0xda, 0x07, 0x01, 0x33, 0x61, 0x6d, 0x01, 0x06
    .db 0xda, 0x07, 0x01, 0x33, 0x61, 0x6d, 0x01, 0x06
reply06_table:
    .db 0xda, 0x07, 0x01, 0x33, 0x68, 0x6d, 0x01, 0x06
    .db 0xda, 0x07, 0x01, 0x33, 0x68, 0x6d, 0x01, 0x06

; A = 0 only if the probe can still be attempted. Keep interrupts enabled.
.org 0x7800
arb_check:
    mov a, 0x42
    cjne a, #0x1d, arb_busy
    mov a, 0x36
    anl a, #0x03
    cjne a, #0x03, arb_busy
    mov dptr, #0x2beb
    movx a, @dptr
    jnz arb_busy
    mov dptr, #0x28d1
    movx a, @dptr
    jnb 0xe0, arb_busy
    mov a, 0x4c
    jb 0xe1, arb_busy
    mov a, 0x4b
    anl a, #0x96
    ret
arb_busy:
    mov a, #1
    ret
arb_fallback:
    ; Do not consume the packet or restart the original DR_SWAP timer.
    orl 0x5c, #0x08
    lcall restore_sink_tx_ok
    ljmp 0x13d8

; Dedicated PD3 SOP probe only. Leave stock 632C and all other callers intact.
; Mirror 6337..6363. Pre-computes 0x103E | 0x01 into B before sampling 0x1080
; so only 5 residual boundaries (and 0 XDATA reads) remain before strobe.
.org 0x7900
probe_commit:
    push 0xa8
    mov dptr, #0x10b5
    movx a, @dptr
    push 0xe0
    anl a, #0xf9
    movx @dptr, a
    movx a, @dptr
    orl a, #0x04
    movx @dptr, a
    mov dptr, #0x10b2
    movx a, @dptr
    push 0xe0
    anl a, #0xfe
    movx @dptr, a
    mov dptr, #0x2a35
    movx a, @dptr
    push 0xe0
    mov dptr, #0x10e3
    movx a, @dptr
    anl a, #0x07
    mov dptr, #0x2a35
    movx @dptr, a

    ; Serialize ISR-visible state with the strobe. Never wait with EA cleared.
    clr 0xaf
    mov a, 0x4c
    jb 0xe1, commit_abort
    mov a, 0x4b
    anl a, #0x96
    jnz commit_abort
    mov dptr, #0x28d1
    movx a, @dptr
    jnb 0xe0, commit_abort
    anl a, #0xfe
    movx @dptr, a
    push 0x4b
    anl 0x4b, #0xf0
    ; Pre-compute strobe value in B and save/clear bit 0x40 before sampling 0x1080
    push 0xf0
    mov c, 0x40
    clr a
    rlc a
    push 0xe0
    clr 0x40
    mov dptr, #0x103e
    movx a, @dptr
    orl a, #0x01
    mov 0xf0, a
    ; Status sampled by stock ISR 48A4, acknowledged at 48D3. Do not ACK here.
    mov dptr, #0x1080
probe_sample:
    movx a, @dptr
    anl a, #0x96
    jnz commit_unreserve
    mov 0x82, #0x3e         ; DPH is already 0x10 -> DPTR = 0x103E
    mov a, 0xf0
probe_trigger:
    movx @dptr, a
    ; Second sample before re-enabling IRQ. No attempt to unsend a strobe.
    mov 0x82, #0x80         ; DPH is still 0x10 -> DPTR = 0x1080
    movx a, @dptr
    anl a, #0x96
    jnz ambiguous_strobe
    orl 0x5c, #0x04
    pop 0xe0                ; drop saved bit 0x40 (keep cleared)
    pop 0xf0                ; restore B
    pop 0xe0                ; drop saved 0x4B
    pop 0xe0                ; drop saved 0x2A35
    pop 0xe0                ; drop saved 0x10B2
    pop 0xe0                ; drop saved 0x10B5
    pop 0xa8
    clr a
    ret
ambiguous_strobe:
    ; Already submitted. Do not write status, clear TX, or fake completion.
    pop 0xe0                ; drop saved bit 0x40
    pop 0xf0                ; restore B
    pop 0xe0                ; drop saved 0x4B
    pop 0xe0                ; drop saved 0x2A35
    pop 0xe0                ; drop saved 0x10B2
    pop 0xe0                ; drop saved 0x10B5
    orl 0x5c, #0x28
    pop 0xa8
    mov a, #2
    ret
commit_unreserve:
    pop 0xe0
    rrc a
    mov 0x40, c             ; restore original bit 0x40
    pop 0xf0                ; restore B
    pop 0x4b
    mov dptr, #0x28d1
    movx a, @dptr
    orl a, #0x01
    movx @dptr, a
commit_abort:
    mov dptr, #0x2a35
    pop 0xe0
    movx @dptr, a
    mov dptr, #0x10b2
    pop 0xe0
    movx @dptr, a
    mov dptr, #0x10b5
    pop 0xe0
    movx @dptr, a
    pop 0xa8
    mov a, #1
    ret

.org 0x7880
validate_tx_result:
    ; TX request is not proof of success. Require stock success-like flag
    ; and no conflicting result before consuming a possible identity.
    mov a, 0x4b
    anl a, #0x87
    cjne a, #0x01, ambiguous_identity
    mov a, 0x4c
    jb 0xe1, ambiguous_identity
    ljmp handle_probe_rx
ambiguous_identity:
    orl 0x5c, #0x08
    lcall restore_sink_tx_ok
    ljmp router_fallback

.org 0x78b0
deferred_ready:
    ; Never force TX-ready. Stock Source Ready 10FA also restores Rp.
    mov dptr, #0x28d1
    movx a, @dptr
    jnb 0xe0, wait_native
    anl 0x5c, #0xdf
    lcall restore_sink_tx_ok
wait_native:
    ljmp 0x13d8

; -----------------------------------------------------------------------------
; 0x7D60: Source-First Port A DRP Policy (replaces JB 0x3A, 0x191A at 0x18FB)
; Ported to Baseus VL103 138.81.2.38 (bit 0x3A, @0x75, 0x2F/0x30, 0x41/0x44/0x45/0x46).
;   - Port A unattached (0x46 == 0x03 or 0x06):
;       * Charger ready on Port B (@0x75==0x05 and 0x2F|0x30!=0):
;           Source-preferred DRP (0x44=0x05) waiting in Unattached.SRC (0x45=0x06)
;       * Charger attached, no contract yet (@0x75==0x05, 0x2F|0x30==0):
;           Keep/revert to stock Sink-first DRP (0x44=0x04, 0x45=0x03)
;       * No charger (@0x75!=0x05):
;           Revert to stock Sink-first DRP (clear 0x3A, 0x44=0x04, 0x45=0x03)
; -----------------------------------------------------------------------------
.org 0x7d60
s2_policy:
    mov a, 0x46
    cjne a, #0x03, s2_pol_not3
    sjmp s2_pol_unattached
s2_pol_not3:
    cjne a, #0x06, s2_pol_done
s2_pol_unattached:
    mov r0, #0x75
    mov a, @r0
    cjne a, #0x05, s2_pol_no_charger
    mov a, 0x2f
    orl a, 0x30
    jz s2_pol_not_ready
    mov a, 0x44
    cjne a, #0x05, s2_pol_to_source
    mov a, 0x46                     ; already source-first: if detach left it in
    cjne a, #0x03, s2_pol_done      ; Unattached.SNK (0x03), push back to 0x06
    mov 0x45, #0x06
    sjmp s2_pol_done
s2_pol_to_source:
    setb 0x3a
    mov 0x41, #0x08
    mov 0x44, #0x05                 ; Source-preferred DRP (bit2 DRP | bit0 SRC)
    mov 0x45, #0x06                 ; Unattached.SRC (advertise Rp)
    sjmp s2_pol_done
s2_pol_not_ready:
    mov a, 0x44
    cjne a, #0x05, s2_pol_stock
    sjmp s2_pol_revert
s2_pol_stock:
    jb 0x3a, s2_pol_done            ; replayed original stock block 0x190F..0x1917
    setb 0x3a
    mov 0x41, #0x08
    mov 0x44, #0x04
    mov 0x45, #0x03
    sjmp s2_pol_done
s2_pol_no_charger:
    mov a, 0x44
    cjne a, #0x05, s2_pol_done
s2_pol_revert:
    clr 0x3a
    mov 0x41, #0x08
    mov 0x44, #0x04
    mov 0x45, #0x03
s2_pol_done:
    ljmp 0x191a


; -----------------------------------------------------------------------------
; 0x7DC0: DP Status Update Hook (replaces LCALL 0x342B at 0x0F46)
; In Source+PD3, ALWAYS report HPD Low (0x1A) in DP Status Update (exact match
; to the official Nintendo Switch 2 dock), preventing stale HPD High from
; suppressing the 0x1A -> 0x9A rising edge on hot replugs or locked attaches.
; In Sink mode (Windows solo without charger), passes through 100% stock.
; -----------------------------------------------------------------------------
.org 0x7dc0
dp_status_hook:
    mov a, 0x36
    jnb 0xe0, dp_st_stock   ; Sink (Windows solo) -> 100% stock!
    jnb 0x03, dp_st_stock   ; PD 2.0 -> 100% stock!
    mov dptr, #0x2944       ; clear HPD High bit -> DP Status Update replies 0x1A (HPD Low)
    movx a, @dptr
    anl a, #0x7f
    movx @dptr, a
    mov dptr, #0x2945
    movx a, @dptr
    anl a, #0xfe
    movx @dptr, a
    mov a, #0x01
    mov dptr, #0x294a       ; HPD_CODE = 1 (Low)
    movx @dptr, a
    mov dptr, #0x2949       ; HPD_PREV = 1 (Low)
    movx @dptr, a
    clr 0x1b                ; clear any stale HPD Attention before DP Configure
dp_st_stock:
    ljmp 0x342b
