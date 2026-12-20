class HargassnerMesureRow extends HTMLElement {
 constructor(){super();this.attachShadow({mode:"open"});}
 setConfig(config){this.config=config;this.render();}
 set hass(hass){this._hass=hass;this.render();}
 render(){
  if(!this.config||!this._hass)return;
  if(!this.value){
    const style=document.createElement("style");style.textContent=":host{display:block}button{width:100%;display:flex;align-items:center;gap:12px;padding:0;min-height:40px;border:0;background:none;color:var(--primary-text-color);font:inherit;text-align:left;cursor:pointer}ha-icon{color:var(--state-icon-color);width:24px;flex:none;margin-right:4px}.name{flex:1;min-width:0}.value{white-space:nowrap;color:var(--primary-text-color)}";
    const row=document.createElement("button");row.type="button";const icon=document.createElement("ha-icon");icon.setAttribute("icon",this.config.icon||"mdi:gauge");const label=document.createElement("span");label.className="name";label.textContent=this.config.name||this.config.entity;
    this.value=document.createElement("span");this.value.className="value";row.append(icon,label,this.value);
    row.onclick=()=>this.dispatchEvent(new CustomEvent("hass-more-info",{detail:{entityId:this.config.entity},bubbles:true,composed:true}));this.shadowRoot.append(style,row);
  }
  const state=this._hass.states[this.config.entity]?.state;
  const translations={online:"En ligne",offline:"Hors ligne",True:"Oui",False:"Non",true:"Oui",false:"Non",STATE_OFF:"Arrêté",STATE_ON:"Actif",STATE_HEATING:"Chauffage",STATE_REDUCTION:"Réduit",STATE_REDUCTION_TRANSITION:"Transition vers le réduit",STATE_IGNITION:"Allumage",STATE_EFFICIENCY_FIRE:"Combustion",STATE_DEASHING:"Décendrage",STATE_CHARGING:"En charge",STATE_STANDBY:"En veille",STATE_WAITING:"En attente",STATE_ERROR:"Défaut",STATE_FAULT:"Défaut",STATE_STOPPING:"Arrêt en cours",STATE_COOLING:"Refroidissement",STATE_CLEANING:"Nettoyage",STATE_STARTING:"Démarrage",unknown:"Inconnu",unavailable:"Indisponible"};
  let value=state==null?"Indisponible":translations[state]??state;
  if(this.config.unit&&state!=null&&state.trim()!==""&&Number.isFinite(Number(state)))value=new Intl.NumberFormat("fr-FR",{maximumFractionDigits:2}).format(Number(state))+" "+this.config.unit;
  if(this.config.boolean&&state==="True")value=this.config.on||"Actif";
  if(this.config.boolean&&state==="False")value=this.config.off||"Inactif";
  this.value.textContent=value;
 }
}
customElements.define("hargassner-mesure-row-v2",HargassnerMesureRow);
