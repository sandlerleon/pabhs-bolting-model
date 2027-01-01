# -*- coding: utf-8 -*-
"""Controller v2: the sequence/interlock logic of plc_verify.py with the corrections found when
the verification was extended, and the stronger properties that found them.

Changes against v1 (each is a named 'fix' so it can be removed again in the mutation test):
  gas_before_bolt    HEAD_CLOSE -> BOLT also requires gas clearance (v1 relied on the next scan's
                     hold; the stated requirement 'tool motion begins only with gas clearance' was
                     checked only on leaving ATMOS_CHECK)
  head_lock_confirm  HEAD_OPEN -> OPEN requires a head position/lock confirmation (v1: automatic)
  phys_confirm       bolt counters change only with an independent physical confirmation
                     (presence/position sensing), not on the tool's own completion signal alone
  resume_memory      the stored interrupted mode is never overwritten by a rest or abnormal mode
                     (v1: an ESD while in HOLD or IDLE stored 'HOLD' or 'IDLE')
  resume_route       an opening interrupted after the last bolt was removed resumes with HEAD_OPEN
                     (v1 routed it to GASKET, i.e. started to close a drum that was being opened)
  clear_resume       the stored mode is cleared when an operation completes (v1 kept it, so a
                     HEAD_OPEN memory sent every later cycle back to HEAD_OPEN: closing impossible)
  engage_confirm     HEAD_CLOSE -> BOLT no longer sets the engaged-bolt counter to N; in BOLT each
                     bolt is counted as engaged only on its own physical confirmation (spin-on to
                     seating sensed independently of the tool), torque verification starts only
                     when all N are engaged, and an interrupted bolting resumes in BOLT with both
                     counters retained (v1 and the first v2 set e = N on head alignment alone)

Properties checked, on every transition / from every reachable state, for every input vector:
  I1  entering a tool-motion mode requires gas clearance (generalised from v1's I1)
  I2-I7  as in v1
  I8  the stored interrupted mode is never overwritten by a rest or abnormal mode
  I9  a bolt counter changes only with independent physical confirmation, by at most one bolt
      per scan, on every transition (resetting the verified count to zero is an invalidation and
      is allowed)
  I10 OPEN is entered only with head lock confirmed
  I11 a bolt is torque-verified only when all N bolts are confirmed engaged
  L1  a completed state (OPEN or CLOSED) is reachable (v1's liveness check)
  L2  BOTH completed states remain reachable (each operation stays completable)
  P1  bounded progress: with every sensor reporting success, no hazard, and operator inputs given,
      the controller reaches a completed state within B scans from every reachable state
  P2  recovery: from every HOLD or ESD state, under the same cooperative inputs, the controller
      re-enters the interrupted phase with both bolt counters unchanged
  P3  alternation: under the same inputs, a completed opening is followed by a completed closing
      and vice versa

Explicit-state enumeration of the logic model; it does not verify a PLC implementation or the
physical sensors that produce the inputs.

    python jms/plc_verify2.py
"""
import itertools
import json
import os
from collections import deque

HERE = os.path.dirname(os.path.abspath(__file__))
STATES = ["IDLE", "ATMOS_CHECK", "UNBOLT", "HEAD_OPEN", "OPEN", "GASKET", "HEAD_CLOSE",
          "BOLT", "LEAK_TEST", "AWAIT_SIGNOFF", "CLOSED", "HOLD", "ESD_SAFE"]
INPUTS = ["gas_ok", "esd", "torque_ok", "angle_ok", "head_aligned", "head_locked", "leak_ok",
          "phys_ok", "start", "confirm", "reset"]
MOTION = {"UNBOLT", "BOLT"}
HEAD_MOTION = {"HEAD_OPEN", "HEAD_CLOSE"}
OPERATING = {"UNBOLT", "HEAD_OPEN", "GASKET", "HEAD_CLOSE", "BOLT", "LEAK_TEST", "AWAIT_SIGNOFF"}
TERMINAL = {"OPEN", "CLOSED"}

INTERLOCKS_V1 = {"gas_before_unbolt", "no_head_move_engaged", "sequence_lock",
                 "leak_before_closed", "signoff_before_closed", "esd", "gas_hold"}
FIXES = {"gas_before_bolt", "head_lock_confirm", "phys_confirm", "resume_memory",
         "resume_route", "clear_resume", "engage_confirm"}
ALL_V2 = INTERLOCKS_V1 | FIXES
COMBOS = [dict(zip(INPUTS, v)) for v in itertools.product([False, True], repeat=len(INPUTS))]
COOP = dict(zip(INPUTS, [True] * len(INPUTS)))
COOP["esd"] = False


def atmos_route(eng, ver, leak, resume, N, il, recovery):
    if not recovery:
        return "UNBOLT" if eng == N else "GASKET"
    if "engage_confirm" in il and resume == "BOLT" and ver < N:
        return "BOLT"                                  # interrupted bolting: continue it
    if eng == 0:
        if resume == "HEAD_OPEN" or ("resume_route" in il and resume == "UNBOLT"):
            return "HEAD_OPEN"
        return "GASKET"
    if eng < N:
        return "UNBOLT"
    if ver < N:
        return "BOLT"
    if not leak:
        return "LEAK_TEST"
    if resume == "AWAIT_SIGNOFF":
        return "AWAIT_SIGNOFF"
    return "UNBOLT"


def remember(mode, resume, il):
    """Mode to store on an interruption."""
    if "resume_memory" in il:
        return mode if mode in OPERATING else resume
    return mode if mode != "ESD_SAFE" else resume          # v1 behaviour


def step(st, i, N, il, recovery=True):
    mode, eng, ver, leak, resume = st
    if "esd" in il and i["esd"]:
        return ("ESD_SAFE", eng, ver, leak, remember(mode, resume, il))
    if mode == "ESD_SAFE":
        if i["reset"] and not i["esd"]:
            return ("IDLE", eng, ver, leak, resume if recovery else "IDLE")
        return st
    if "gas_hold" in il and mode in MOTION and not i["gas_ok"]:
        return ("HOLD", eng, ver, leak, remember(mode, resume, il))
    if mode == "HOLD":
        if i["gas_ok"] and i["confirm"]:
            return (resume, eng, ver, leak, resume)
        return st
    if mode == "IDLE":
        return ("ATMOS_CHECK", eng, ver, leak, resume) if i["start"] else st
    if mode == "HEAD_OPEN" and eng > 0 and "no_head_move_engaged" in il:
        return st
    if mode == "ATMOS_CHECK":
        nxt = atmos_route(eng, ver, leak, resume, N, il, recovery)
        if nxt in MOTION and not (i["gas_ok"] or "gas_before_unbolt" not in il):
            return st
        return (nxt, eng, ver, leak, resume)
    phys = i["phys_ok"] or "phys_confirm" not in il
    if mode == "UNBOLT":
        if eng > 0 and i["torque_ok"] and phys:
            eng -= 1
        if eng == 0 or "no_head_move_engaged" not in il:
            if i["confirm"]:
                return ("HEAD_OPEN", eng, 0, False, resume)
        return ("UNBOLT", eng, ver, leak, resume)
    if mode == "HEAD_OPEN":
        if i["head_locked"] or "head_lock_confirm" not in il:
            return ("OPEN", eng, ver, leak, "IDLE" if "clear_resume" in il else resume)
        return st
    if mode == "OPEN":
        return ("IDLE", eng, ver, leak, resume) if i["start"] else st
    if mode == "GASKET":
        if i["confirm"] and (eng == 0 or "no_head_move_engaged" not in il):
            return ("HEAD_CLOSE", eng, ver, leak, resume)
        return st
    if mode == "HEAD_CLOSE":
        if i["head_aligned"] and (i["gas_ok"] or "gas_before_bolt" not in il):
            return ("BOLT", 0 if "engage_confirm" in il else N, 0, False, resume)
        return st
    if mode == "BOLT":
        if "engage_confirm" in il and eng < N:
            if phys:
                eng += 1                               # one bolt confirmed engaged
            return ("BOLT", eng, ver, leak, resume)
        ok = i["torque_ok"] and i["angle_ok"] and phys
        if ver < N and (ok or "sequence_lock" not in il):
            ver += 1
        if ver == N:
            return ("LEAK_TEST", eng, ver, leak, resume)
        return ("BOLT", eng, ver, leak, resume)
    if mode == "LEAK_TEST":
        if i["leak_ok"]:
            return ("AWAIT_SIGNOFF", eng, ver, True, resume)
        if "leak_before_closed" not in il:
            return ("AWAIT_SIGNOFF", eng, ver, False, resume)
        return st
    if mode == "AWAIT_SIGNOFF":
        if i["confirm"] or "signoff_before_closed" not in il:
            return ("CLOSED", eng, ver, leak, "IDLE" if "clear_resume" in il else resume)
        return st
    if mode == "CLOSED":
        return ("ATMOS_CHECK", eng, ver, leak, resume) if i["start"] else st
    raise ValueError(mode)


def invariants(st, i, nx, N):
    bad = []
    mode, eng, ver, leak, rho = st
    nmode, neng, nver, nleak, nrho = nx
    if nmode in MOTION and mode not in MOTION and mode != "HOLD" and not i["gas_ok"]:
        bad.append("I1")
    if nmode in HEAD_MOTION and neng > 0:
        bad.append("I2")
    if (nmode == "BOLT" or mode == "BOLT") and nver > ver and (
            not (i["torque_ok"] and i["angle_ok"]) or nver - ver > 1):
        bad.append("I3")
    if nmode == "CLOSED" and mode != "CLOSED":
        if not nleak or nver != N:
            bad.append("I4")
        if not i["confirm"]:
            bad.append("I5")
    if i["esd"] and nmode != "ESD_SAFE":
        bad.append("I6")
    if mode in MOTION and not i["gas_ok"] and not i["esd"] and nmode in MOTION:
        bad.append("I7")
    if nrho != rho and nrho not in OPERATING and nmode not in TERMINAL:
        bad.append("I8")
    if (neng != eng or nver > ver) and (not i["phys_ok"] or abs(neng - eng) > 1):
        bad.append("I9")
    if nmode == "OPEN" and mode != "OPEN" and not i["head_locked"]:
        bad.append("I10")
    if nver > ver and neng < N:
        bad.append("I11")
    return bad


def explore(N, il, recovery=True, props=True):
    start = ("CLOSED", N, N, True, "IDLE")
    seen = {start: None}
    q = deque([start])
    viol, succ, n_trans = {}, {}, 0
    while q:
        st = q.popleft()
        row = set()
        for i in COMBOS:
            nx = step(st, i, N, il, recovery)
            row.add(nx)
            n_trans += 1
            for b in invariants(st, i, nx, N):
                viol[b] = viol.get(b, 0) + 1
            if nx not in seen:
                seen[nx] = st
                q.append(nx)
        succ[st] = row
    pred = {s: set() for s in seen}
    for s, row in succ.items():
        for x in row:
            pred[x].add(s)

    def back(target):
        can = set(s for s in seen if s[0] in target)
        dq = deque(can)
        while dq:
            x = dq.popleft()
            for p in pred[x]:
                if p not in can:
                    can.add(p)
                    dq.append(p)
        return can
    l1 = back(TERMINAL)
    can_open, can_closed = back({"OPEN"}), back({"CLOSED"})
    out = {"states": len(seen), "transitions": n_trans, "violations": dict(sorted(viol.items())),
           "modes_reachable": len({s[0] for s in seen}),
           "L1_failing_states": sum(1 for s in seen if s not in l1),
           "L2_failing_states": sum(1 for s in seen if s not in can_open or s not in can_closed),
           "L2_example": next(([list(s)] for s in sorted(seen) if s not in can_open or s not in can_closed), [])}
    if props:
        # P1 bounded progress under the cooperative environment
        worst, stuck = 0, 0
        for s in seen:
            cur, k = s, 0
            while True:
                cur = step(cur, COOP, N, il, recovery)
                k += 1
                if cur[0] in TERMINAL:
                    worst = max(worst, k)
                    break
                if k > 10 * N + 50:
                    stuck += 1
                    break
        # P2 recovery to the interrupted phase with counters retained
        allowed = {m: {m} for m in OPERATING}
        allowed["HEAD_CLOSE"] = {"GASKET", "HEAD_CLOSE"}     # re-confirm gasket, then close
        allowed["UNBOLT"] = {"UNBOLT", "HEAD_OPEN"}          # all bolts already out: lift the head
        p2_bad, p2_checked, p2_ex = 0, 0, None
        for s in seen:
            if s[0] not in ("HOLD", "ESD_SAFE") or s[4] not in OPERATING:
                continue
            p2_checked += 1
            cur, k = s, 0
            while cur[0] not in OPERATING and k < 20:
                cur = step(cur, COOP, N, il, recovery)
                k += 1
            if cur[0] not in allowed[s[4]] or cur[1:3] != s[1:3]:
                p2_bad += 1
                p2_ex = p2_ex or [list(s), list(cur)]
        # P3 alternation: under cooperative inputs a completed opening is followed by a closing
        # and vice versa (the drum is decoked between them)
        p3_bad, p3_ex = 0, None
        for s in seen:
            if s[0] not in TERMINAL:
                continue
            cur, k = step(s, COOP, N, il, recovery), 1
            while cur[0] not in TERMINAL and k < 10 * N + 50:
                cur = step(cur, COOP, N, il, recovery)
                k += 1
            if cur[0] == s[0]:
                p3_bad += 1
                p3_ex = p3_ex or [list(s), list(cur)]
        out.update({"P3_failing_states": p3_bad, "P3_example": p3_ex})
        out.update({"P1_bound_scans": worst, "P1_failing_states": stuck,
                    "P2_states_checked": p2_checked, "P2_failing_states": p2_bad, "P2_example": p2_ex})
    return out


def failures(r):
    f = sorted(r["violations"])
    for k in ("L1", "L2", "P1", "P2", "P3"):
        if r.get(k + "_failing_states"):
            f.append(k)
    return f


def main():
    out = {"inputs": INPUTS, "input_vectors": len(COMBOS), "modes": STATES, "fixes": sorted(FIXES),
           "v1_logic": {}, "v2_full": {}, "v2_as_specified": {}, "mutants": {}}
    for N in (4, 8, 12, 32, 48):
        v1 = explore(N, INTERLOCKS_V1)
        v2 = explore(N, ALL_V2)
        asis = explore(N, ALL_V2, recovery=False, props=False)
        out["v1_logic"][str(N)] = v1
        out["v2_full"][str(N)] = v2
        out["v2_as_specified"][str(N)] = asis
        print("N=%-3d v1 logic: states %-5d fails %s" % (N, v1["states"], failures(v1)))
        print("      v2: states %-5d transitions %-8d fails %s  P1 bound %d scans  P2 checked %d"
              % (v2["states"], v2["transitions"], failures(v2) or "none", v2["P1_bound_scans"],
                 v2["P2_states_checked"]))
        print("      v2 without resume rule: states %d, L1-deadlocked %d" % (asis["states"], asis["L1_failing_states"]))
    for drop in sorted(ALL_V2):
        r = explore(4, ALL_V2 - {drop})
        out["mutants"][drop] = failures(r)
        print("mutant without %-22s -> %s" % (drop, failures(r) or "NOT DETECTED"))
    out["all_mutants_detected"] = all(out["mutants"].values())
    json.dump(out, open(os.path.join(HERE, "plc_verify2_results.json"), "w"), indent=1)
    print("all mutants detected:", out["all_mutants_detected"])


if __name__ == "__main__":
    main()
