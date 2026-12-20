// Applies the saved language and theme before first paint; the modules take over once loaded.
'use strict';
(()=>{
 const pref=(key,fallback)=>{try{return localStorage.getItem('splicairn.'+key)||fallback}catch{return fallback}};
 const lang=pref('language',navigator.language.startsWith('ar')?'ar':'en')==='ar'?'ar':'en';
 const theme=pref('theme','system');
 const root=document.documentElement;
 root.lang=lang;
 root.dir=lang==='ar'?'rtl':'ltr';
 root.dataset.theme=theme==='system'?(matchMedia('(prefers-color-scheme: dark)').matches?'dark':'light'):theme;
})();
