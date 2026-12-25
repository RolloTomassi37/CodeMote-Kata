// Build the independent static page and a local double-click demo. No Core redistribution.
const fs=require('node:fs'), path=require('node:path'), esbuild=require('esbuild')
const root=path.resolve(__dirname,'../..'),dir=path.join(root,'public/live2d')
const widget=path.join(__dirname,'node_modules/live2d-widgets')
const read=file=>fs.readFileSync(path.join(dir,file),'utf8')
const data=(file,type)=>'data:'+type+';base64,'+fs.readFileSync(path.join(dir,file)).toString('base64')
fs.mkdirSync(path.join(dir,'vendor/chunk'),{recursive:true})
for(const file of ['dist/chunk/index2.js','dist/waifu-tips.js','LICENSE']){
  fs.copyFileSync(path.join(widget,file),path.join(dir,'vendor',file.replace(/^dist\//,'')))
}
const model='arch chan model0.model3.json'
const manifest=JSON.parse(read('arch/'+model)), files=manifest.FileReferences
const assets={}
for(const file of [model,files.Moc,files.Physics,files.DisplayInfo,...files.Expressions.map(x=>x.File),...files.Textures]){
  if(!/^[\w ./-]+$/.test(file)||file.includes('..')||file.startsWith('/'))throw Error('Invalid asset')
  assets['./arch/'+file]=data('arch/'+file,file.endsWith('.png')?'image/png':'application/octet-stream')
}
const bundle=esbuild.buildSync({
  entryPoints:[path.join(dir,'study.js')],bundle:true,format:'iife',target:'es2020',
  write:false,legalComments:'inline',minify:false
}).outputFiles[0].text
// Only the widget sees these adapters. No globals or browser controls are replaced.
const script='(function(){const assets='+JSON.stringify(assets)+';\n'+
  'const fetch=file=>{ if(!Object.hasOwn(assets,file))throw Error("Missing embedded asset");return window.fetch(assets[file]) };\n'+
  'function Image(){const img=new window.Image();Object.defineProperty(img,"src",{set(key){img.setAttribute("src",assets[key])},get(){return img.getAttribute("src")}});return img}\n'+
  bundle+'\n})();'
const css=read('style.css').replace('scene.png',data('scene.png','image/png'))
const sources=[read('../companion/dialogue.js'),script]
const html=read('index.html').replace('<link rel="stylesheet" href="style.css">',()=>'<style>'+css+'</style>')
  .replace(/<script src="\.\.\/companion[\s\S]+?<\/body>/,()=>sources.map(s=>'<script>'+s.replace(/<\/script/gi,'<\\/script')+'</script>').join('\n')+'</body>')
const notice=['Arch-chan by RavioliMavioli · https://github.com/Speykious/arch-chan',read('arch/LICENSE.md'),
 'Live2D Widget 1.0.1 · https://github.com/stevenjoezhang/live2d-widget',read('vendor/LICENSE')].join('\n')
fs.mkdirSync(path.join(root,'private'),{recursive:true})
fs.writeFileSync(path.join(root,'private','Arch-chan-Live2D.html'),html+'\n<!--\n'+notice.replaceAll('--','- -')+'\n-->\n')
console.log('Generated standalone HTML with '+Object.keys(assets).length+' character assets.')
