/** Incremental local simulation. No network, timers, or per-frame replay of history. */
import {evaluateCompletedInputs,INPUT_LIMITS} from './verified-combat.js';
import {battleAttackAvailable} from './combat-damage.js';

export function createCompletedCombatClient(battle,{now,onHit=()=>{},onHealth=()=>{},onError=()=>{}}){
    let current=structuredClone(battle),closed=false,packet=null;
    const events=[],requestId=crypto.randomUUID();
    const time=()=>Math.max(current.inputState.upToAt,Math.min(now(),battle.deadline-1));
    function apply(outcome){
        const previous=current.health;
        current=outcome.battle;
        for(const hit of outcome.hits)onHit(hit,hit.healthAfter);
        if(previous!==current.health)onHealth(current.health);
    }
    function evaluate(input,endAt){
        return evaluateCompletedInputs(current,{firstInputSeq:current.inputState.nextSeq,events:input,endAt},endAt);
    }
    function advance(){
        if(closed||packet||current.health<=0)return current;
        try{apply(evaluate([],time()));}catch(error){onError(error);}
        return current;
    }
    function record(input){
        if(closed||packet||events.length>=INPUT_LIMITS.total||!battleAttackAvailable(battle,now())||current.health<=0)return false;
        const at=time(),event={...input,seq:current.inputState.nextSeq,at};
        try{
            const outcome=evaluate([event],at);
            // Keep the log before callbacks: a lethal hit can synchronously start settlement.
            events.push(event);apply(outcome);return true;
        }catch(error){
            if(!['INPUT_MELEE_RATE','INPUT_BOW_RATE','INPUT_SHORT_PULL','INPUT_TAP_POINT','INPUT_AFTER_VICTORY'].includes(error.reason))onError(error);
            return false;
        }
    }
    return {
        completion:true,requestId,
        tap:p=>record({type:'tap',x:p.x,y:p.y}),
        shoot:(origin,pull)=>record({type:'shoot',origin,pull}),
        switchMode:mode=>record({type:'switch',mode}),advance,
        completionPacket(){
            if(!packet){advance();packet={battleId:battle.id,completionProtocol:1,combatVersion:2,damageVersion:battle.damageVersion,inputProtocol:1,firstInputSeq:0,events:structuredClone(events),endAt:current.inputState.upToAt};}
            return structuredClone(packet);
        },
        async flush(){return current;},async settle(){return advance();},
        get current(){return current;},get confirmed(){return current;},get pendingCount(){return 0;},
        destroy(){closed=true;}
    };
}
