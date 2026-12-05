import {arenaProjection} from './verified-combat-view.js';
import {ARENA} from './verified-combat.js';
import {verifiedInputFor} from './backend-client.js';
import { recordBattleModeSwitch,canAttackBackendBattle } from './backend-client.js';
import { equippedBow, equippedWeapon } from './combat-rules.js';
import { launchVelocity, arrowPoint, arrowHits, archeryControlLayout, boundedArenaPull } from './archery-core.js';
import { farmView } from './viewport.js';

export class ArcheryControls {
    constructor(encounter) {
        this.encounter=encounter;this.scene=encounter.scene;this.arrows=[];this.selected=!!encounter.spec.flying;this.drag=null;this.nextShot=0;
        const s=this.scene;
        this.path=s.add.graphics().setDepth(37);
        this.bow=s.add.image(0,0,'shortbow').setDisplaySize(88,88).setDepth(38).setVisible(false).setInteractive({cursor:'grab'});
        this.button=s.add.image(0,0,'combat_bow_button').setDisplaySize(62,62).setDepth(38).setInteractive({cursor:'pointer'});
        this.meleeButton=s.add.image(0,0,'combat_melee_button').setDisplaySize(62,62).setDepth(38).setInteractive({cursor:'pointer'});
        this.meleeLabel=s.add.text(0,0,'',{fontSize:'12px',align:'center',color:'#fff2cc',fontStyle:'bold',stroke:'#3b271d',strokeThickness:3}).setOrigin(.5).setDepth(39);
        this.label=s.add.text(0,0,'',{fontSize:'13px',align:'center',color:'#fff2cc',fontStyle:'bold'}).setOrigin(.5).setDepth(39);
        this.help=s.add.text(0,0,'',{fontSize:'13px',color:'#fff2cc',backgroundColor:'#593b27',padding:5,align:'center'}).setOrigin(.5).setDepth(39);
        this.layout=()=>{
            const view=farmView(s),{bow,help}=archeryControlLayout(view);
            // Keep both selectors at the lower left, clear of the central bow/pull path.
            const unit=1/view.zoom,size=Math.max(62,48*unit),x=view.left+12*unit+size/2;
            const bottom=view.top+view.height,button={x,y:bottom-112*unit-size/2};
            const melee={x,y:button.y-size-28*unit},labelGap=size/2+8*unit;
            this.meleeButton.setDisplaySize(size,size).setPosition(melee.x,melee.y);
            this.button.setDisplaySize(size,size);
            this.meleeLabel.setPosition(melee.x,melee.y+labelGap);
            const verified=this.encounter.battle?.inputProtocol===1?arenaProjection(s).to(ARENA.bow):bow;this.bow.setPosition(verified.x,verified.y);this.button.setPosition(button.x,button.y);this.label.setPosition(button.x,button.y+labelGap);this.help.setPosition(help.x,help.y);
            // Parent/visual viewport notifications must not discard a held gesture.
            if(this.drag){this.drag.origin={x:this.bow.x,y:this.bow.y};this.aim(this.drag.pointer);}else this.pointBow(-Math.PI/2);
        };
        s.events.on('farm-viewport-resize',this.layout);this.layout();
        const select=ranged=>{if(!ranged&&this.encounter.spec.flying||ranged&&!this.getBow())return;if(this.selected===ranged)return;this.selected=ranged;this.cancel();if(this.encounter.battle)recordBattleModeSwitch(this.encounter.battle.id,ranged?'ranged':'melee',this.encounter.battle);this.refresh();};
        this.button.on('pointerdown',()=>select(true));this.meleeButton.on('pointerdown',()=>select(false));
        this.bow.on('pointerdown',pointer=>{
            // Cooldown limits arrow release, not the start of the next draw. Ignoring
            // pointerdown here loses the whole held gesture even after cooldown ends.
            if(!this.selected||!this.getBow()||this.encounter.result||!this.ready()||this.drag&&this.drag.id!==pointer.id)return;
            this.drag={id:pointer.id,pointer,origin:{x:this.bow.x,y:this.bow.y}};this.aim(pointer);
        });
        this.move=pointer=>{if(this.drag?.id===pointer.id)this.aim(pointer);};
        this.up=pointer=>{if(this.drag?.id!==pointer.id)return;if(/cancel/i.test(pointer.event?.type||''))this.cancel();else this.release(pointer);};
        this.out=this.up;
        // Leaving the canvas while held is not a cancellation; Phaser reports the outside release.
        this.gameout=()=>{if(this.drag?.pointer.isDown===false)this.cancel();};
        this.blur=()=>this.cancel();
        this.update=(_,delta)=>this.tick(delta);
        s.input.on('pointermove',this.move);s.input.on('pointerup',this.up);s.input.on('pointerupoutside',this.out);s.input.on('gameout',this.gameout);s.game.events.on('blur',this.blur);
        s.events.on('update',this.update);
        this.refresh();
    }
    ready(){return this.scene.registry.get('farmLoadState')?.phase==='ready'&&(!this.encounter.battle||canAttackBackendBattle(this.encounter.battle));}
    getBow(){return equippedBow(this.scene.myFarmData||this.scene.farmData);}
    pointBow(rotation){
        // Other bow art faces right. King's bow faces left with a 22.5° tilt;
        // normalize only its combat image before applying the shared aim angle.
        const king=this.getBow()?.icon==='kingbow';
        this.bow.setFlipX(king).setRotation(rotation+(king?Math.PI/8:0));
    }
    aim(pointer){
        const p=pointer.positionToCamera(this.scene.cameras.main);
        if(this.encounter.battle?.inputProtocol===1){const projection=arenaProjection(this.scene);this.verifiedPull=boundedArenaPull(projection.from(p),ARENA);this.velocity=this.verifiedPull?launchVelocity(ARENA.bow,this.verifiedPull):null;this.path.clear();if(this.velocity)for(let t=0;t<1.5;t+=.055){const point=projection.to(arrowPoint(ARENA.bow,this.velocity,t));this.path.fillStyle(0xffedb2,.8).fillCircle(point.x,point.y,2);}return;}
        this.velocity=launchVelocity(this.drag.origin,p);this.path.clear();
        if(!this.velocity)return;
        this.pointBow(Math.atan2(this.velocity.y,this.velocity.x));
        for(let t=0;t<1.5;t+=.055){const p=arrowPoint(this.drag.origin,this.velocity,t);this.path.fillStyle(0xffedb2,.8).fillCircle(p.x,p.y,2);}
    }
    cancel(){this.drag=null;this.velocity=null;this.verifiedPull=null;this.path.clear();this.pointBow(-Math.PI/2);}
    release(pointer){
        if(!this.drag||this.drag.id!==pointer.id)return;
        this.aim(pointer);const origin=this.drag.origin,velocity=this.velocity,pull=this.verifiedPull,bow=this.getBow();this.cancel();
        if(!velocity||!bow||!this.ready()||this.encounter.result||this.scene.time.now<this.nextShot)return;
        if(this.encounter.battle?.inputProtocol===1){if(verifiedInputFor(this.encounter.battle).shoot({...ARENA.bow},pull))this.nextShot=this.scene.time.now+250;return;}
        this.nextShot=this.scene.time.now+250;
        const image=this.scene.add.image(origin.x,origin.y,'arrow').setDisplaySize(44,10).setDepth(36);
        this.arrows.push({origin,velocity,weapon:bow,time:0,image,last:origin});
    }
    tick(delta){
        if(this.encounter.result){this.destroy();return;}
        this.refresh();
        if(this.encounter.battle?.inputProtocol===1)return;
        for(let i=this.arrows.length-1;i>=0;i--){
            const a=this.arrows[i];a.time+=Math.max(0,delta)/1000;
            const p=arrowPoint(a.origin,a.velocity,a.time);
            a.image.setPosition(p.x,p.y).setRotation(Math.atan2(p.y-a.last.y,p.x-a.last.x));
            const hit=this.ready()&&(this.encounter.moles||[this.encounter.sprite]).some(sprite=>sprite.active&&arrowHits(a.last,p,sprite.getBounds()));
            a.last=p;
            if(hit||a.time>2.5){a.image.destroy();this.arrows.splice(i,1);if(hit)this.encounter.arrowHit(a.weapon);if(this.encounter.result)break;}
        }
    }
    refresh(){
        const bow=this.getBow(),available=!!bow;
        if(!available&&this.selected){this.selected=false;this.cancel();}
        this.button.setVisible(true).setAlpha(available?(this.selected?1:.65):.4);this.label.setVisible(true);this.meleeButton.setAlpha(this.encounter.spec.flying?.85:this.selected?.65:1);if(this.encounter.spec.flying)this.meleeButton.setTint(0xaaaaaa);else this.meleeButton.clearTint();this.meleeLabel.setText(this.encounter.spec.flying?'近戰無效':this.selected?'近戰':'近戰 ✓');this.bow.setVisible(available&&this.selected);
        this.help.setText(!this.ready()&&!this.encounter.result?'怪物進場中，抵達後可攻擊':available?(this.selected?'按住弓往後拉，放開射箭\n虛線為預估彈道，請預判飛行方向':'切換弓箭後，拖曳瞄準射擊'):(this.encounter.spec.archery?`點擊${this.encounter.spec.name}可用近戰武器攻擊。`:'飛行怪物需弓箭！請先到倉庫配備。'));
        this.label.setText(!available?'未裝備弓':this.selected?'弓箭 ✓':'弓箭');
        if(bow&&this.bow.texture.key!==bow.icon){
            this.bow.setTexture(bow.icon).setDisplaySize(88,88);
            this.bow.input?.hitArea?.setTo(0,0,this.bow.width,this.bow.height);
            if(this.drag)this.aim(this.drag.pointer);else this.pointBow(-Math.PI/2);
        }
        this.encounter.rangedWeapon=this.selected?bow:null;
    }
    destroy(){
        if(this.destroyed)return;this.destroyed=true;
        const s=this.scene;s.input.off('pointermove',this.move);s.input.off('pointerup',this.up);s.input.off('pointerupoutside',this.out);s.input.off('gameout',this.gameout);s.game.events.off('blur',this.blur);s.events.off('update',this.update);s.events.off('farm-viewport-resize',this.layout);
        this.arrows.forEach(a=>a.image.destroy());this.arrows=[];
        [this.path,this.bow,this.button,this.label,this.help,this.meleeButton,this.meleeLabel].forEach(o=>o.destroy());
    }
}
