"""Run an actual seeded match or a Gymnasium rollout; no learning package required."""
from env.lib.paths import data_file
import argparse,json,time
from copy import deepcopy
from pathlib import Path
from env.game.engine import Match
from env.game.bots import BaselinePolicy


def play_match(seed=0,max_decisions=2000,domain_randomization=True):
    game=Match(seed,domain_randomization=domain_randomization);policy=BaselinePolicy()
    for _ in range(max_decisions):
        if game.finished:break
        for p in list(game.living_players):
            phase=game.action_phase(p)
            if phase=='planning':policy.plan(game,p.index)
            elif phase not in('waiting','terminal'):game.apply(p.index,policy.choose(game,p.index))
        game.pool.audit(game)
    if not game.finished:raise RuntimeError('Match did not finish within decision budget')
    return game


def planning_actions(game,player):
    clone=game.clone();actions=[];original=clone.apply
    for other in clone.players:
        if other.index!=player:other.ready=False
    def record(index,action):
        if index==player:actions.append(deepcopy(action))
        original(index,action)
    clone.apply=record;BaselinePolicy().plan(clone,player);return actions


def play_gym(seed=0,domain_randomization=True):
    from env.game.gym import TFTEnv
    environment=TFTEnv(domain_randomization=domain_randomization);observation,info=environment.reset(seed=seed);policy=BaselinePolicy();queued=[]
    for step in range(environment.max_steps):
        phase=environment.game.action_phase(environment.game.players[environment.player])
        if phase=='planning':
            if not queued:queued=planning_actions(environment.game,environment.player)
            action=queued.pop(0)
        else:queued=[];action=policy.choose(environment.game,environment.player)
        observation,reward,terminated,truncated,info=environment.step(environment.action_id(action))
        if terminated or truncated:return environment,{'steps':step+1,'reward':reward,'terminated':terminated,'truncated':truncated,'placement':info['placement']}
    raise RuntimeError('Gym rollout did not finish')


def play_aec(seed=0,domain_randomization=True):
    """All eight seats use replaceable external policies through the AEC API."""
    from env.game.pettingzoo import raw_env
    environment=raw_env(domain_randomization=domain_randomization);environment.reset(seed=seed)
    policy=BaselinePolicy();queued={agent:[]for agent in environment.possible_agents}
    prior_round=environment.game.round_index;returns={agent:0. for agent in environment.possible_agents}
    for agent in environment.agent_iter():
        observation,reward,terminated,truncated,info=environment.last()
        returns[agent]+=reward
        if terminated or truncated:
            environment.step(None);continue
        game=environment.game;index=environment.agent_name_mapping[agent]
        if game.round_index!=prior_round:
            queued={name:[]for name in environment.possible_agents};prior_round=game.round_index
        phase=game.action_phase(game.players[index])
        if phase=='planning':
            if not queued[agent]:queued[agent]=planning_actions(game,index)
            action=queued[agent].pop(0)
            if not observation['action_mask'][environment.action_id(action)]:
                queued[agent]=planning_actions(game,index);action=queued[agent].pop(0)
        else:
            queued[agent]=[];action=policy.choose(game,index)
        action_id=environment.action_id(action)
        if not observation['action_mask'][action_id]:raise RuntimeError('Baseline selected a masked AEC action')
        environment.step(action_id)
    return environment,{'steps':environment.steps,'returns':returns,
                        'terminated':environment.game.finished,
                        'truncated':not environment.game.finished,
                        'placements':[p.placement for p in environment.game.players]}


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--seed',type=int,default=0);parser.add_argument('--mode',choices=['match','gym','aec'],default='gym');parser.add_argument('--output',type=Path)
    parser.add_argument('--domain-randomization',action=argparse.BooleanOptionalAction,default=True,help='Sample uncertain combat mechanics (default: enabled)')
    args=parser.parse_args()
    if args.output:args.output=data_file(args.output)
    start=time.perf_counter()
    if args.mode=='match':
        game=play_match(args.seed,domain_randomization=args.domain_randomization);result={'mode':'match','seed':args.seed,'placements':[p.placement for p in game.players],'final_round':game.round_name,'pool_conserved':game.pool.audit(game),'state':game.snapshot(omniscient=True)}
    elif args.mode=='aec':
        environment,result=play_aec(args.seed,domain_randomization=args.domain_randomization);result.update(mode='aec',seed=args.seed,round=environment.game.round_name,pool_conserved=environment.game.pool.audit(environment.game))
    else:
        environment,result=play_gym(args.seed,domain_randomization=args.domain_randomization);result.update(mode='gym',seed=args.seed,round=environment.game.round_name,pool_conserved=environment.game.pool.audit(environment.game))
    result['domain_randomization']=args.domain_randomization
    result['seconds']=round(time.perf_counter()-start,3)
    if args.output:args.output.parent.mkdir(parents=True,exist_ok=True);args.output.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({k:v for k,v in result.items()if k!='state'},indent=2))

if __name__=='__main__':main()
