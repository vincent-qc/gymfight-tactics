"""Additional local hook and context-dependent probes for the joint search."""


def local_hooks(add):
    # Keep Kennen's one-second cadence, radius, damage and AP coefficient fixed.
    add('DA_Kennen19', 'proc_stacking', 'zap_order', 'current_target_first',
        'for v in sim.enemies(u):', 'for v in sorted(sim.enemies(u), key=lambda v: v.uid != u.target):')
    # The speed bonus is fixed. Does reviving start a new attack cycle?
    add('DA_Olaf19', 'interruption', 'revive_cycle', 'reset',
        "sim.buff(u,'as',_base_as(u));sim.emit('revive',u);return True",
        "sim.buff(u,'as',_base_as(u))\n"
        "        if u.action_kind=='attack':\n"
        "            u.attack_generation+=1;u.next_action=sim.t;u.attack_ready_at=sim.t\n"
        "        sim.emit('revive',u);return True")
    for width in (.15, .5):
        add('DA_Illaoi19', 'spell_geometry', 'tentacle_width', width,
            'length=2, width=.25', f'length=2, width={width}')
        add('DA_Qiyana19', 'spell_geometry', 'dash_width', width,
            '    span=distance(u.pos,target.pos)\n    return [v for v in sim.enemies(u) if distance(u.pos,v.pos)+distance(v.pos,target.pos)<=span+1]',
            f'    from env.combat.projectiles import segment_hits\n    return segment_hits(sim,u,target.pos,{width})')
    add('DA_Evelynn19', 'movement_order', 'blink_tie', 'shortest',
        'else -p[0]),distance(p,u.pos)', 'else -p[0]),-distance(p,u.pos)')
    add('DA_Galio19', 'spell_geometry', 'damage_leader_tie', 'nearest',
        'key=lambda x:(x.damage,x.uid)', 'key=lambda x:(x.damage,-distance(u.pos,x.pos),x.uid)')
    add('DA_Leona19', 'spell_geometry', 'beam_priority', 'nearest',
        'victims[beam%len(victims)]', 'victims[0]')
    add('DA_RenataGlasc19', 'proc_stacking', 'toxin_priority', 'expire',
        "sim.dot(u,v,_ap(u,'ToxinDamageAP')*count,15,'magic')",
        "sim.dot(u,v,_ap(u,'ToxinDamageAP')*count,15,'magic')\n"
        "        def expire(key='toxin:'+v.uid, n=count):\n"
        "            u.champion_state[key]=max(0,u.champion_state.get(key,0)-n)\n"
        "        sim.later(15,expire)")
    add('DA_Alune19', 'proc_stacking', 'overkill_split', 'post_mitigation',
        '_packet(sim, u, other, index, share * excess / (dealt + excess) / len(recipients))',
        "sim.damage(u,other,excess/len(recipients),'magic')")
    add('DA_Ekko19', 'proc_stacking', 'rewind_tick', 'include_current_tick',
        'dt/max(dt,record[0]-sim.t)', 'dt/max(dt,record[0]-sim.t+dt)')
    add('DA_Lillia19', 'proc_stacking', 'weaken_order', 'before_hit',
        "_packet(sim,u,v,1);sim.cc(v,'weaken_amp',5)", "sim.cc(v,'weaken_amp',5);_packet(sim,u,v,1)")
    add('DA_Varus19', 'proc_stacking', 'slow_order', 'before_hit',
        "sim.damage(u,v,n if v is target else n*.5,'physical');sim.cc(v,'slow',4,source=u,magnitude=.2)",
        "sim.cc(v,'slow',4,source=u,magnitude=.2);sim.damage(u,v,n if v is target else n*.5,'physical')")
    add('DA_Renekton19', 'proc_stacking', 'spin_hp', 'snapshot',
        "    for v in _area(sim,u,u.pos,1):sim.damage(u,v,.08*u.stat('max_hp')+_ad(u,'DamageAD'),'physical')",
        "    damage=.08*u.stat('max_hp')+_ad(u,'DamageAD')\n"
        "    for v in _area(sim,u,u.pos,1):sim.damage(u,v,damage,'physical')")
    for ticks in (3, 10):
        add('DA_Seraphine19_Indie', 'multihit_spacing', 'notes', ticks,
            "for i in range(5):_after(sim,u,(i+1)*.5,lambda: _hit(sim,u,target,[550,825,1160][u.star-1]*u.stat('ap')/100/5,'magic'))",
            f"for i in range({ticks}):_after(sim,u,(i+1)*2.5/{ticks},lambda: _hit(sim,u,target,[550,825,1160][u.star-1]*u.stat('ap')/100/{ticks},'magic'))")
    for fraction in (.5, .75):
        add('DA_Sett19', 'multihit_spacing', 'punch_spacing', fraction,
            'i*_spacing(2)', f'i*_spacing(2)*{fraction}')
    add('DA_Gnar19', 'proc_stacking', 'rock_speed_order', 'before_impact',
        '    attack_plan(sim, u, target, PLAN)\n    # Pinned AttackSpeedCalc1: 9% attack speed, scaled by current AP.\n'
        "    if u.attacks%3==0:sim.buff(u,'as',u.base_as*.09*u.stat('ap')/100)",
        "    if u.attacks%3==0:sim.buff(u,'as',u.base_as*.09*u.stat('ap')/100)\n"
        "    attack_plan(sim, u, target, PLAN)")


def contextual(add, owners):
    # Does a permanent attack-speed proc rescale the outstanding cooldown?
    add('*', 'proc_stacking', 'speed_proc_phase', 'rescale_remaining',
        'if duration is None:u.stats[key]=u.stats.get(key,0)+value',
        "if duration is None:\n"
        "            active=key=='as' and u.action_kind=='attack' and u.attack_ready_at>self.t\n"
        "            if active:old_speed=self.attack_speed(u)\n"
        "            u.stats[key]=u.stats.get(key,0)+value\n"
        "            if active:\n"
        "                ratio=old_speed/self.attack_speed(u)\n"
        "                u.attack_ready_at=self.t+(u.attack_ready_at-self.t)*ratio\n"
        "                if u.next_action>self.t:u.next_action=self.t+(u.next_action-self.t)*ratio",
        'engine.py')
    # Shared equipment/trait hypotheses are diagnostics, never champion votes.
    if 'DA_Pentakill19' in owners:
        for axis, old, values in [('as', "'as':.7", (.56, .84)), ('armor', "'armor':20", (16, 24)),
                                  ('mr', "'mr':20", (16, 24)), ('ad', 'ad=40', (32, 48)),
                                  ('hp', 'hp=500', (400, 600))]:
            for x in values:
                if axis in ('ad', 'hp'):
                    add('DA_Pentakill19', 'summons_and_history', 'ghoul_' + axis, x,
                        'sim.summon(source, name, ', f'sim.summon(source, name, {axis}={x}, ',
                        'trait/da_pentakill19.py')
                else:
                    add('DA_Pentakill19', 'summons_and_history', 'ghoul_' + axis, x,
                        old, f"'{axis}':{x}", 'engine.py')
        add('DA_Pentakill19', 'summons_and_history', 'spawn_position', 'near_owner',
            'position=victim.pos', 'position=source.pos', 'trait/da_pentakill19.py')
    if 'DA_ProtectorsVow' in owners:
        for duration in (4, 8):
            add('DA_ProtectorsVow', 'proc_stacking', 'shield_duration', duration,
                "effect(cid,'ProcShield%MaxHealth'),45)", f"effect(cid,'ProcShield%MaxHealth'),{duration})",
                'item/protectorsvow.py')
    if 'DA_SteraksGage' in owners:
        add('DA_SteraksGage', 'proc_stacking', 'decay', 'exponential',
            'shield[1]-value*.05/duration', 'shield[1]*.05**(.05/duration)', 'item/steraksgage.py')
    if 'DA_SunfireCape' in owners:
        add('DA_SunfireCape', 'proc_stacking', 'burn_tie', 'unburned',
            "if targets:burn(sim,u,cid,targets[0],",
            "if targets:burn(sim,u,cid,min(targets,key=lambda v:(distance(u.pos,v.pos),state(u,cid).get('burn_'+v.uid,0)>sim.t)),",
            'item/sunfirecape.py')
