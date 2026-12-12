"""Extract the ready game's cube transition rules into a headless backend."""
from pathlib import Path
import re
ROOT = Path(__file__).resolve().parent
source = (ROOT/'game/src/player/Player.js').read_text(encoding='utf-8')
names = ['_checkSnapJump','_isFallingPastThreshold','flipMod','playerIsFalling','updateJump','checkCollisions']
methods=[]
for name in names:
    match=re.search(r'^    '+name+r'\(.*?(?=^    \w+\(|^})',source,re.S|re.M)
    if not match:raise RuntimeError(name)
    methods.append(match.group(0))
prefix='''// Adapted from brokemutt/gdweb at the pinned commit in provenance.json.
// Physics/collision method bodies are extracted unchanged; visual callbacks are stubs.
const PLAYER_GAME_CAMERA_X=419, JUMP_VELOCITY=1.916398;
const OBJECT_TYPE_SOLID="solid", OBJECT_TYPE_HAZARD="hazard";
const OBJECT_TYPE_PORTAL_SHIP="portal_fly", OBJECT_TYPE_PORTAL_CUBE="portal_cube";
export class CubePlayer {
 constructor(level) { this.level=level; this._scene={_playerWorldX:0};
   this._gameLayer={getNearbySectionObjects:x=>level.near(x),getFloorY:()=>0,getCeilingY:()=>null}; this.reset(); }
 reset() {this.p={y:30,lastY:30,yVelocity:0,onGround:true,canJump:true,isJumping:false,
 gravityFlipped:false,isFlying:false,upKeyDown:false,upKeyPressed:false,isDead:false};
 this._scene._playerWorldX=0;this._lastLandObject=null;this._lastXOffset=0;this.rotateActionActive=false;this.success=false;}
 runRotateAction(){this.rotateActionActive=true;}
 stopRotation(){this.rotateActionActive=false;}
 hitGround(){this.p.lastGroundY=this.p.y;this.p.yVelocity=0;this.p.onGround=true;this.p.canJump=true;this.p.isJumping=false;this.stopRotation();}
 killPlayer(){this.p.isDead=true;}
 _playPortalShine(){}
 enterShipMode(){this.success=true;}
 exitShipMode(){}
'''
(ROOT/'backend').mkdir(exist_ok=True)
(ROOT/'backend/cube_player.mjs').write_text(prefix+'\n'.join(methods)+'\n}\n',encoding='utf-8')
# Definitions and parser are data-only; remove their browser imports.
loader=(ROOT/'game/src/world/LevelLoader.js').read_text(encoding='utf-8')
loader=re.sub(r'^import .*?;\s*','',loader,flags=re.M)
constants='''import pako from './pako.esm.mjs';
const TILE_SIZE2=60,COLOR_GREEN=65280,OBJECT_TYPE_SOLID="solid",OBJECT_TYPE_HAZARD="hazard",OBJECT_TYPE_PORTAL_SHIP="portal_fly";
const OBJECT_TYPE2_SOLID="solid",OBJECT_TYPE2_HAZARD="hazard",OBJECT_TYPE2_DECORATIVE="deco",OBJECT_TYPE2_PORTAL="portal",OBJECT_TYPE2_PAD="pad",OBJECT_TYPE2_RING="ring",OBJECT_TYPE2_TRIGGER="trigger",OBJECT_TYPE2_SPEED="speed",OBJECT_TYPE2_FLY="fly",OBJECT_TYPE2_CUBE="cube";
'''
(ROOT/'backend/level_loader.mjs').write_text(constants+loader,encoding='utf-8')
print('Extracted ready-game transitions and level definitions')
