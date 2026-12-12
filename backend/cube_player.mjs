// Adapted from brokemutt/gdweb at the pinned commit in provenance.json.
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
    _checkSnapJump(landedObject) {
        const snapPatterns = [
            { dx: 240, dy: 60 },
            { dx: 300, dy: -60 },
            { dx: 180, dy: 120 }
        ],
        previousObject = this._lastLandObject;

        if (previousObject && previousObject !== landedObject && previousObject.type === OBJECT_TYPE_SOLID) {
            const prevX = previousObject.x,
                prevY = previousObject.y,

                newX = landedObject.x,
                newY = landedObject.y,

                gravityAxis = this.p.gravityFlipped ? -1 : 1;
            
            let isSnappable = false;
            for (const pattern of snapPatterns)
                if (Math.abs(newX - (prevX + pattern.dx)) <= 2 &&
                    Math.abs(newY - (prevY + pattern.dy * gravityAxis)) <= 2) {
                    isSnappable = true;
                    break;
                }
                
            if (isSnappable) {
                const targetX = landedObject.x + this._lastXOffset,
                    currentX = this._scene._playerWorldX;
                let snappedX;
                snappedX = Math.abs(targetX - currentX) <= 2 ? targetX : targetX > currentX ? currentX + 2 : currentX - 2,
                this._scene._playerWorldX = snappedX;    
            }
        }
        
        this._lastLandObject = landedObject,
        this._lastXOffset = this._scene._playerWorldX - landedObject.x;
    }

    _isFallingPastThreshold() {
        return this.p.gravityFlipped ? this.p.yVelocity > 0.25 : this.p.yVelocity < -0.25;
    }
    // returns 1 or -1 based on gravity direction

    flipMod() {
        return this.p.gravityFlipped ? -1 : 1;
    }
    // starts the rotation animation for when the player is airborne

    playerIsFalling() {
        return this.p.gravityFlipped ? this.p.yVelocity > 3.832796 : this.p.yVelocity < 3.832796;
    }

    updateJump(deltaTime) {
        if (this.p.isFlying)
            this._updateFlyJump(deltaTime);
        else {
            if (this.p.upKeyDown && this.p.canJump) // jump
                this.p.isJumping = true,
                this.p.onGround = false,
                this.p.canJump = false,
                this.p.upKeyPressed = false,
                this.p.yVelocity = 22.360064 * this.flipMod(),
                this.runRotateAction();
            else { if (this.p.isJumping) // rising
                    this.p.yVelocity -= JUMP_VELOCITY * deltaTime * this.flipMod(),
                    this.playerIsFalling() && (
                        this.p.isJumping = false,
                        this.p.onGround = false
                    );
                else {
                    // falling
                    if (this.playerIsFalling() && (this.p.canJump = false),
                    this.p.yVelocity -= JUMP_VELOCITY * deltaTime * this.flipMod(),
                    
                    this.p.gravityFlipped
                        ? this.p.yVelocity = Math.min(this.p.yVelocity, 30)
                        : this.p.yVelocity = Math.max(this.p.yVelocity, -30),
                        
                    this._isFallingPastThreshold() && !this.rotateActionActive &&
                        this.runRotateAction(),
                        
                    // if
                    this.playerIsFalling()) {
                        let isFallingFast;
                        isFallingFast = this.p.gravityFlipped
                            ? this.p.yVelocity > 4
                            : this.p.yVelocity < -4,
                            
                        isFallingFast && (this.p.onGround = false);
                    }
                }
            }
        }
    }
    // ship flying

    checkCollisions(cameraX) {
        const halfSize = 30, // 80% sure this is half size
            worldX = cameraX + PLAYER_GAME_CAMERA_X,
            playerY = this.p.y,
            lastPlayerY = this.p.lastY,
            innerMargin = this.p.isFlying ? 12 : 20;
        
        this.p.collideTop = 0,
        this.p.collideBottom = 0,
        this.p.onCeiling = false;
        
        let landedOnObject = false;
        const nearbyObjects = this._gameLayer.getNearbySectionObjects(worldX);
        
        for (let object of nearbyObjects) {
            let objectLeft = object.x - object.w / 2,
                objectRight = object.x + object.w / 2,
                objectBottom = object.y - object.h / 2,
                objectTop = object.y + object.h / 2;

            if (!(worldX + 30 <= objectLeft || worldX - 30 >= objectRight || playerY + halfSize <= objectBottom || playerY - halfSize >= objectTop)) {
                
                if (object.type !== OBJECT_TYPE_PORTAL_SHIP) { // ship portal

                    if (object.type !== OBJECT_TYPE_PORTAL_CUBE) { // cube portal

                        if (object.type === OBJECT_TYPE_HAZARD) // hazard
                            return void this.killPlayer();
                        
                        if (object.type === OBJECT_TYPE_SOLID) { // solid
                            let topEdge = playerY - halfSize + innerMargin,
                                lastTopEdge = lastPlayerY - halfSize + innerMargin,
                                bottomEdge = playerY + halfSize - innerMargin,
                                lastBottomEdge = lastPlayerY + halfSize - innerMargin;
                            
                            const crashMargin = 9,
                                isCrashing =
                                    worldX + crashMargin > objectLeft &&
                                    worldX - crashMargin < objectRight &&
                                    playerY + crashMargin > objectBottom &&
                                    playerY - crashMargin < objectTop,

                                landingOnTop = (this.p.yVelocity <= 0 || this.p.onGround) &&
                                    (topEdge >= objectTop || lastTopEdge >= objectTop);

                            // cube crashing
                            if (isCrashing && !landingOnTop) return void this.killPlayer();

                            if (worldX + 30 - 5 > objectLeft && worldX - 30 + 5 < objectRight) {
                                if ((topEdge >= objectTop || lastTopEdge >= objectTop) && (this.p.yVelocity <= 0 || this.p.onGround)) {
                                    // land on top of block
                                    this.p.y = objectTop + halfSize, 
                                    this.hitGround(), 
                                    landedOnObject = true, 
                                    this.p.collideBottom = objectTop, 
                                    this.p.isFlying || this._checkSnapJump(object);
                                    continue;
                                }
                                if ((bottomEdge <= objectBottom || lastBottomEdge <= objectBottom) && (this.p.yVelocity >= 0 || this.p.onGround) && this.p.isFlying) {
                                    // hit ceiling in ship mode    
                                    this.p.y = objectBottom - halfSize, 
                                    this.hitGround(), 
                                    this.p.onCeiling = true, 
                                    this.p.collideTop = objectBottom;
                                    continue;
                                }
                            }
                        }
                    } else 
                        // cube portal
                        object.activated || (
                            object.activated = true,
                            this._playPortalShine(object),
                            this.exitShipMode()
                        );
                } else
                    // ship portal
                    object.activated || (
                        object.activated = true,
                        this._playPortalShine(object),
                        this.enterShipMode(object)
                    );
            }
        }
        
        // crush between ceiling and ground
        if (0 !== this.p.collideTop && 0 !== this.p.collideBottom) {
            if (Math.abs(this.p.collideTop - this.p.collideBottom) < 48)
                return void this.killPlayer();
        }

        // ground
        let floorY = this._gameLayer.getFloorY();
        landedOnObject || this.p.y <= floorY + 30 && (
            this.p.y = floorY + 30,
            this.hitGround()
        );

        // ceiling
        let ceilingY = this._gameLayer.getCeilingY();
        if (null !== ceilingY && this.p.y >= ceilingY - 30 && (
            this.p.y = ceilingY - 30,
            this.hitGround(),
            this.p.onCeiling = true
        ),
        
        // if
        this.p.isFlying) {
            const onFloor = this.p.y <= floorY + 30,
                isOnCeiling = null !== ceilingY && this.p.y >= ceilingY - 30;

            landedOnObject || onFloor || 0 !== this.p.collideTop || isOnCeiling || (
                this.p.onGround = false
            );
        }
    }
    // draws hitboxes for debugging

}
