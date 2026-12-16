const h = React.createElement
const {useEffect, useState} = React
const gb = n => (n / 2**30).toFixed(1) + ' GiB'
const speed = n => n >= 1048576 ? (n/1048576).toFixed(2)+' MiB/s' : (n/1024).toFixed(1)+' KiB/s'

function Chart({history, fields, max=100}) {
  return h('svg', {viewBox:'0 0 600 120', preserveAspectRatio:'none', 'aria-hidden':true},
    ...fields.map(([key,color]) => h('polyline', {
      key, stroke:color, fill:'none', strokeWidth:2.5, vectorEffect:'non-scaling-stroke',
      points:history.map((d,i) => [600-(history.length-1-i)*600/59,116-d[key]*112/max].join(',')).join(' ')
    })))
}

function App(){
  const [history, setHistory] = useState([])
  const [online, setOnline] = useState(false)
  const [query, setQuery] = useState('')
  useEffect(()=>{
    let ws, timer, stopped=false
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
    return ()=>{stopped=true; clearTimeout(timer); ws.close()}
  },[])
  const d = history.at(-1)
  if(!d) return h('p',null,'Connecting to VAY Monitor…')
  const rows = d.tasks.filter(([name,pid]) => (name+' '+pid).toLowerCase().includes(query.trim().toLowerCase()))
  const mint='#59e6b6', blue='#8cb6ff'
  return h(React.Fragment,null,
    h('header',null,h('strong',null,'VAY',h('span',null,' Monitor')),
      h('b',{className:online?'live':''},online?'●  Live':'Reconnecting · stale data')),
    h('h1',null,'System overview'),
    h('p',null,d.host+'  ·  '+d.os+'  ·  Up '+Math.floor(d.uptime/3600)+'h '+Math.floor(d.uptime/60%60)+'m'),
    h('section',null,
      ...[['CPU',d.cpu,d.cores+' logical CPUs',mint],
          ['Memory',d.ram,gb(d.available)+' available of '+gb(d.memory),blue],
          ['Disk',d.disk,gb(d.free)+' free of '+gb(d.storage),'#f8bb78']]
        .map(([name,value,detail,color])=>h('article',{key:name},
          name,h('div',null,value.toFixed(1)+'%'),
          h('aside',null,h('i',{style:{width:value+'%',background:color}})),detail))),
    h('section',{className:'charts'},
      h('article',null,h('h2',null,'Resource usage'),
        h('label',{style:{color:mint}},'CPU'),h('label',{style:{color:blue}},'Memory'),
        h(Chart,{history,fields:[['cpu',mint],['ram',blue]]}),'Last 60 samples · 0–100%'),
      h('article',null,h('h2',null,'Network traffic'),
        h('label',{style:{color:mint}},'↓ '+speed(d.down)),h('label',{style:{color:blue}},'↑ '+speed(d.up)),
        h(Chart,{history,fields:[['down',mint],['up',blue]],max:Math.max(1,...history.flatMap(x=>[x.down,x.up]))}),
        'Last 60 samples · auto scale')),
    h('article',null,h('header',null,h('h2',null,'Top processes'),
      h('input',{type:'search',placeholder:'Filter by name or PID','aria-label':'Filter processes',value:query,onChange:e=>setQuery(e.target.value)})),
      'Top 50 by resident memory',
      h('table',null,h('thead',null,h('tr',null,...['Name','PID','Memory'].map(t=>h('th',{key:t},t)))),
        h('tbody',null,...rows.map(([name,pid,rss])=>h('tr',{key:pid},
          h('td',null,name),h('td',null,pid),h('td',null,(rss/1048576).toFixed(1)+' MiB'))))),
      !rows.length && 'No matching processes'))
}
ReactDOM.createRoot(document.querySelector('main')).render(h(App))
