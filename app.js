const h = React.createElement
const {useEffect, useState} = React
const gb = n => (n / 2**30).toFixed(1) + ' GiB'
const speed = n => n >= 1048576 ? (n/1048576).toFixed(2)+' MiB/s' : (n/1024).toFixed(1)+' KiB/s'
const value = (n,unit) => n == null ? 'Unavailable' : Math.round(n)+unit
const mint='#59e6b6', blue='#8cb6ff', amber='#f8bb78', lilac='#c5a6ff'
const limits = [
  ['cpu','CPU','%',90], ['ram','Memory','%',90], ['disk','Disk','%',90],
  ['gpu','GPU','%',95], ['cpu_temp','CPU temperature','°C',90], ['gpu_temp','GPU temperature','°C',85]
]

function loadLimits(){
  try { return JSON.parse(localStorage.getItem('vay-limits')) || {} }
  catch { return {} }
}

function exportCSV(rows, seconds){
  const columns = {
    cpu:'cpu_pct',ram:'ram_pct',disk:'disk_pct',down:'download_Bps',up:'upload_Bps',
    read:'disk_read_Bps',write:'disk_write_Bps',cpu_temp:'cpu_C',gpu:'gpu_pct',
    gpu_temp:'gpu_C',gpu_watts:'gpu_W',gpu_fan:'gpu_fan_pct'
  }
  const lines = [['time_utc', ...Object.values(columns)].join(',')]
  for(const row of rows){
    const time = new Date((row.bucket ?? row.ts)*1000).toISOString()
    const readings = Object.keys(columns).map(k=>Number.isFinite(row[k]) ? row[k] : '')
    lines.push([time,...readings].join(','))
  }
  const url = URL.createObjectURL(new Blob([lines.join('\r\n')+'\r\n'],{type:'text/csv;charset=utf-8'}))
  const link = document.createElement('a')
  link.href=url
  link.download='VAY-Monitor-'+seconds+'s-'+Date.now()+'.csv'
  link.click()
  setTimeout(()=>URL.revokeObjectURL(url),30000)
}

function Notifications({active,online}){
  const [enabled,setEnabled]=useState(false)
  const [error,setError]=useState('')
  const seen=React.useRef(new Set())
  const last=React.useRef(new Map())
  async function toggle(){
    if(enabled){ setEnabled(false);return }
    try {
      if(await Notification.requestPermission()!=='granted'){
        setError('Notifications disabled by browser permissions.')
        return
      }
      setError('')
      setEnabled(true)
    } catch { setError('Desktop notifications unavailable.') }
  }
  useEffect(()=>{
    if(!enabled || !online){seen.current.clear();return}
    const now=Date.now()
    for(const [key,name,unit,initial] of active){
      if(seen.current.has(key) || now-(last.current.get(key)??0)<60000) continue
      try {
        new Notification('VAY Monitor',{body:name+' reached '+initial+unit,tag:'vay-'+key})
        last.current.set(key,now)
      } catch {
        setEnabled(false)
        setError('Desktop notifications unavailable.')
        break
      }
    }
    seen.current=new Set(active.map(([key])=>key))
  },[active,enabled,online])
  if(!('Notification' in window)) return h('p',null,'Desktop notifications unavailable.')
  return h('footer',null,
    h('button',{type:'button','aria-pressed':enabled,onClick:toggle},
      enabled?'Disable desktop alerts':'Enable desktop alerts'),
    error && h('p',{role:'status'},error))
}

function Hardware({data}){
  const io=n=>n==null?'Unavailable':speed(n)
  return h('article',{className:'hardware'},
    h('header',null,h('h2',null,'Storage activity'),
      h('span',null,'Read '+io(data.read)+' · Write '+io(data.write))),
    h('p',null,data.drives.length ? data.drives.map(d=>'Disk '+d.id+' · '+d.status).join('  /  ') :
      'Drive health unavailable'),
    h('details',null,h('summary',null,'Logical CPU usage ('+data.per_cpu.length+')'),
      h('section',{className:'cores'},...data.per_cpu.map((load,i)=>
        h('div',{key:i},h('header',null,'CPU '+i,h('span',null,value(load,'%'))),
          h('aside',null,h('i',{style:{width:load+'%',background:mint}})))))))
}

function Alerts({data,online}){
  const [settings, setSettings] = useState(loadLimits)
  const [saved,setSaved] = useState(true)
  function update(key,n){
    const next = {...settings,[key]:n}
    setSettings(next)
    try { localStorage.setItem('vay-limits',JSON.stringify(next)); setSaved(true) }
    catch { setSaved(false) }
  }
  const active = limits.filter(([key,,,initial]) =>
    online && data[key] != null && data[key] >= (settings[key] ?? initial))
  return h('article',{className:'alerts'},
    h('details',null,
      h('summary',null,'Alert thresholds',h('b',{className:online && !active.length?'live':''},
        online ? (active.length ? active.length+' active' : 'None active') : 'Paused')),
      h('p',null,'Alerts appear here while a reading meets or exceeds its threshold. Changes save in this browser.'),
      h('section',null,...limits.map(([key,name,unit,initial])=>
        h('label',{key},name+' '+(settings[key] ?? initial)+unit,
          h('input',{type:'range',min:1,max:unit==='%'?100:110,'aria-label':name+' threshold',
            value:settings[key] ?? initial,onChange:e=>update(key,+e.target.value)})))),
      h(Notifications,{online,active:active.map(([key,name,unit,initial])=>
        [key,name,unit,settings[key]??initial])}),
      !saved && h('b',null,'Browser storage unavailable. Settings apply to this tab only.')),
    h('footer',{role:'status'},...active.map(([key,name,unit,initial])=>
      h('b',{key},name+' ≥ '+(settings[key] ?? initial)+unit))))
}

function Chart({rows, fields, seconds, now, max=100}){
  const step = seconds===60 ? 1 : seconds===900 ? 5 : 300
  const end = Math.floor(now/step)*step
  const marks = []
  for(const [key,color] of fields){
    let points=[], last
    function draw(){
      if(!points.length) return
      const props = {key:key+marks.length, stroke:color, fill:'none', strokeWidth:2.5, vectorEffect:'non-scaling-stroke'}
      marks.push(points.length===1
        ? h('circle',{...props,cx:points[0][0],cy:points[0][1],r:1.5})
        : h('polyline',{...props,points:points.join(' ')}))
      points=[]
    }
    for(const row of rows){
      const t = row.bucket ?? row.ts
      if(t < end-seconds || t > end) continue
      if(row[key]==null || t-last>step*2) draw()
      if(row[key]!=null) points.push([598-(end-t)*596/seconds,116-row[key]*112/max])
      last=t
    }
    draw()
  }
  const clock = t=> new Date(t*1000).toLocaleTimeString([],{
    hour:'2-digit',minute:'2-digit',...(seconds===60 ? {second:'2-digit'} : {})})
  return h(React.Fragment,null,
    h('svg',{viewBox:'0 0 600 120',preserveAspectRatio:'none','aria-hidden':true},...marks),
    h('header',null,clock(end-seconds),clock(end)))
}

function Trends({history}){
  const [seconds,setSeconds] = useState(60)
  const [stored,setStored] = useState(null)
  const [failed,setFailed] = useState(false)
  useEffect(()=>{
    if(seconds===60) return
    const controller = new AbortController()
    let timer
    async function refresh(){
      try{
        const response = await fetch('/history?seconds='+seconds,{
          headers:{'X-VAY':'history'},signal:controller.signal})
        if(!response.ok) throw Error()
        const rows = await response.json()
        if(!controller.signal.aborted){setStored(rows); setFailed(false)}
      } catch {
        if(!controller.signal.aborted) setFailed(true)
      }
      if(!controller.signal.aborted) timer=setTimeout(refresh,seconds===900?5000:30000)
    }
    refresh()
    return ()=>{controller.abort();clearTimeout(timer)}
  },[seconds])
  const rows = seconds===60 ? history : stored
  const d=history.at(-1)
  const peak = Math.max(1,...(rows||[]).flatMap(x=>[x.down,x.up]))
  const ioPeak=Math.max(1,...(rows||[]).flatMap(x=>[x.read??0,x.write??0]))
  const resources=[['cpu',mint,'CPU'],['ram',blue,'RAM'],['disk',amber,'Disk']]
  if(rows?.some(r=>r.gpu!=null)) resources.push(['gpu',lilac,'GPU'])
  const temps=[['cpu_temp',mint,'CPU'],['gpu_temp',lilac,'GPU']].filter(([key])=>rows?.some(r=>r[key]!=null))
  function panel(title,fields,max,scale){
    return h('article',null,
      h('header',null,h('h2',null,title),scale),
      ...fields.map(([key,color,text])=>h('label',{key,style:{color}},text)),
      h(Chart,{rows,fields,seconds,now:d.ts,max}))
  }
  return h(React.Fragment,null,
    h('header',{className:'trends'},h('h2',null,'Performance history'),
      h('nav',{'aria-label':'History range'},...[[60,'1 min'],[900,'15 min'],[86400,'24 h']].map(([n,label])=>
        h('button',{key:n,'aria-pressed':n===seconds,onClick:()=>{
          if(seconds!==n){setStored(null);setFailed(false);setSeconds(n)}
        }},label)))),
    h('header',{className:'report'},seconds===60?'Live samples':seconds===900?'5-second samples':'5-minute averages',
      h('button',{disabled:failed || !rows?.length,onClick:()=>exportCSV(rows,seconds)},'Export CSV')),
    !d.recording && h('p',{role:'alert'},'History storage unavailable. Live monitoring continues.'),
    failed ? h('p',null,'History unavailable. Retrying…') :
    !rows ? h('p',null,'Loading history…') :
    !rows.length ? h('p',null,'Waiting for recorded samples…') :
    h('section',{className:'charts'},
      panel('Resource usage',resources,100,'0–100%'),
      panel('Network traffic',[['down',mint,'↓ In'],['up',blue,'↑ Out']],peak,'Peak '+speed(peak)),
      rows.some(r=>r.read!=null) && panel('Disk activity',[['read',mint,'Read'],['write',amber,'Write']],ioPeak,'Peak '+speed(ioPeak)),
      temps.length>0 && panel('Temperature',temps,Math.max(110,...rows.flatMap(r=>[r.cpu_temp,r.gpu_temp])),'°C')))
}

function App(){
  const [history,setHistory] = useState([])
  const [online,setOnline] = useState(false)
  const [query,setQuery] = useState('')
  useEffect(()=>{
    let ws,timer,stopped=false
    function connect(){
      ws = new WebSocket('ws://'+location.host+'/live')
      ws.onmessage = event => {
        const sample = JSON.parse(event.data)
        setHistory(old => [...old.slice(-59),sample])
        setOnline(true)
      }
      ws.onclose = () => {
        setOnline(false)
        if(!stopped) timer=setTimeout(connect,2000)
      }
    }
    connect()
    return ()=>{stopped=true;clearTimeout(timer);ws.close()}
  },[])
  const d=history.at(-1)
  if(!d) return h('p',null,'Connecting to VAY Monitor…')
  const rows=d.tasks.filter(([name,pid])=>(name+' '+pid).toLowerCase().includes(query.trim().toLowerCase()))
  const cards=[
    ['CPU',d.cpu,d.cores+' logical CPUs · '+(d.cpu_temp==null?'Temp unavailable':value(d.cpu_temp,'°C')),mint],
    ['Memory',d.ram,gb(d.available)+' available of '+gb(d.memory),blue],
    ['Disk',d.disk,gb(d.free)+' free of '+gb(d.storage),amber],
    ...d.gpus.map(g=>[g.name,g.load,
      (g.used==null || g.total==null?'VRAM unavailable':gb(g.used*2**20)+' / '+gb(g.total*2**20)+' VRAM')+
      ' · '+(g.temp==null?'Temp unavailable':value(g.temp,'°C'))+
      ' · Power '+value(g.watts,' W')+' · Fan '+value(g.fan,'%'),lilac])]
  return h(React.Fragment,null,
    h('header',null,h('strong',null,'VAY',h('span',null,' Monitor')),
      h('b',{className:online?'live':''},online?'●  Live':'Reconnecting · stale data')),
    h('h1',null,'System overview'),
    h('p',null,d.host+'  ·  '+d.os+'  ·  Up '+Math.floor(d.uptime/3600)+'h '+Math.floor(d.uptime/60%60)+'m'),
    h('section',{className:'cards'},...cards.map(([name,n,detail,color],key)=>h('article',{key},
      name,h('div',null,n==null?'—':n.toFixed(1)+'%'),
      h('aside',null,h('i',{style:{width:(n??0)+'%',background:color}})),detail))),
    h('header',{className:'strip'},
      h('span',null,'↓ '+speed(d.down)+'   ·   ↑ '+speed(d.up)),
      !d.gpus.length && 'NVIDIA GPU unavailable'),
    h(Hardware,{data:d}),h(Alerts,{data:d,online}),h(Trends,{history}),
    h('article',null,h('header',null,h('h2',null,'Top processes'),
      h('input',{type:'search',placeholder:'Filter by name or PID','aria-label':'Filter processes',value:query,onChange:e=>setQuery(e.target.value)})),
      'Top 50 by resident memory',
      h('table',null,h('thead',null,h('tr',null,...['Name','PID','Memory'].map(t=>h('th',{key:t},t)))),
        h('tbody',null,...rows.map(([name,pid,rss])=>h('tr',{key:pid},
          h('td',null,name),h('td',null,pid),h('td',null,(rss/1048576).toFixed(1)+' MiB'))))),
      !rows.length && 'No matching processes'))
}
ReactDOM.createRoot(document.querySelector('main')).render(h(App))
