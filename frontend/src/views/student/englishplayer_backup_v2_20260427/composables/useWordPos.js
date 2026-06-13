const POS_MAP = {
  pron: new Set(['i','you','he','she','it','we','they','me','him','her','us','them','my','your','his','her','its','our','their','mine','yours','hers','ours','theirs','this','that','these','those','someone','somebody','something','anyone','anybody','anything','everyone','everybody','everything','nobody','nothing','one','other','another','each','either','neither','who','whom','whose','which','what','whoever','whomever','myself','yourself','himself','herself','itself','ourselves','yourselves','themselves']),
  noun: new Set(['time','way','year','work','government','day','man','world','life','part','child','eye','woman','place','week','case','point','company','number','group','problem','fact','story','job','word','business','issue','side','kind','head','house','service','friend','father','power','hour','game','line','end','member','law','car','city','community','name','president','team','minute','idea','kid','body','information','back','parent','face','level','office','door','health','person','art','war','history','party','result','morning','reason','research','girl','guy','moment','air','teacher','force','education','foot','boy','age','policy','process','music','market','sense','nation','plan','college','interest','death','experience','effect','class','control','care','field','development','role','effort','rate','heart','drug','show','leader','light','voice','wife','police','mind','price','report','decision','son','view','relationship','town','road','arm','difference','value','building','action','model','season','society','tax','director','position','player','record','paper','space','ground','form','event','official','matter','center','couple','site','project','activity','star','table','need','court','oil','situation','cost','industry','figure','street','image','phone','data','picture','practice','piece','land','product','doctor','wall','patient','worker','news','test','movie','north','support','technology','step','baby','computer','type','attention','film','tree','source','organization','hair','look','century','evidence','window','culture','chance','brother','energy','period','course','summer','plant','opportunity','term','letter','condition','choice','rule','daughter','administration','south','husband','floor','campaign','material','population','call','economy','hospital','church','risk','fire','future','defense','security','bank','west','sport','board','subject','officer','rest','behavior','performance','top','goal','bed','order','author','blood','agency','nature','color','store','sound','movement','page','race','concern','series','language','response','factor','decade','artist','scene','stock','career','treatment','approach','size','dog','fund','media','sign','thought','list','individual','analysis','method','section','rock','region','vehicle','family','radio','union','firm','conversation','turn','cell','skill','charge','resource','writer','argument','cup','theory','impact','chair','sort']),
  verb: new Set(['am','is','are','was','were','be','been','being','have','has','had','do','does','did','will','would','shall','should','may','might','can','could','must','ought','need','dare','used','get','got','gotten','go','went','gone','going','come','came','coming','take','took','taken','taking','make','made','making','see','saw','seen','seeing','know','knew','known','knowing','think','thought','thinking','say','said','saying','tell','told','telling','ask','asked','asking','work','worked','working','try','tried','trying','feel','felt','feeling','become','became','becoming','leave','left','leaving','put','putting','mean','meant','meaning','keep','kept','keeping','let','letting','begin','began','begun','beginning','seem','seemed','seeming','help','helped','helping','show','showed','shown','showing','hear','heard','hearing','play','played','playing','run','ran','running','move','moved','moving','live','lived','living','believe','believed','believing','bring','brought','bringing','happen','happened','happening','write','wrote','written','writing','provide','provided','providing','sit','sat','sitting','stand','stood','standing','lose','lost','losing','pay','paid','paying','meet','met','meeting','include','included','including','continue','continued','continuing','set','setting','learn','learned','learnt','learning','change','changed','changing','lead','led','leading','understand','understood','understanding','watch','watched','watching','follow','followed','following','stop','stopped','stopping','create','created','creating','speak','spoke','spoken','speaking','read','reading','allow','allowed','allowing','add','added','adding','spend','spent','spending','grow','grew','grown','growing','open','opened','opening','walk','walked','walking','win','won','winning','offer','offered','offering','remember','remembered','remembering','love','loved','loving','consider','considered','considering','appear','appeared','appearing','buy','bought','buying','wait','waited','waiting','serve','served','serving','die','died','send','sent','sending','expect','expected','build','built','building','stay','stayed','staying','fall','fell','falling','cut','cutting','reach','reached','reaching','kill','killed','killing','remain','remained','remaining','suggest','suggested','suggesting','raise','raised','raising','pass','passed','passing','sell','sold','selling','require','required','requiring','decide','decided','deciding','pull','pulled','pulling']),
  adj: new Set(['good','better','best','bad','worse','worst','big','bigger','biggest','small','smaller','smallest','little','less','least','much','more','most','many','high','higher','highest','low','lower','lowest','long','longer','longest','great','greater','greatest','young','younger','youngest','old','older','oldest','new','newer','newest','right','wrong','true','false','same','different','early','earlier','earliest','late','later','latest','important','possible','impossible','public','private','sure','certain','clear','unclear','easy','easier','easiest','difficult','hard','harder','hardest','special','particular','general','specific','whole','full','empty','free','busy','ready','able','unable','likely','unlikely','necessary','available','similar','various','several','main','major','minor','local','national','international','personal','professional','political','social','economic','financial','medical','military','environmental','cultural','historical','traditional','modern','current','recent','future','past','present','former','latter','aware','afraid','angry','happy','sad','sorry','glad','proud','ashamed','jealous','lonely','bored','tired','sick','healthy','strong','weak','dead','alive','awake','asleep','beautiful','ugly','pretty','handsome','attractive','clean','dirty','rich','poor','expensive','cheap','thick','thin','fat','heavy','light','deep','shallow','wide','narrow','fast','slow','quick','bright','dark','loud','quiet','safe','dangerous','comfortable','convenient','efficient','effective','sufficient','adequate','appropriate','relevant','consistent','dependent','independent','visible','legal','formal','official','direct','exact','perfect','complete','active','positive','absolute','permanent','constant','fixed','flexible','soft','smooth','sharp','fresh','sweet','bitter','hot','cold','warm','cool','dry','wet','pure','single','double','alone','together']),
  adv: new Set(['very','really','quite','rather','pretty','fairly','extremely','incredibly','absolutely','completely','totally','entirely','fully','hardly','barely','scarcely','seldom','rarely','never','always','often','frequently','usually','sometimes','occasionally','already','yet','still','just','only','even','also','too','either','neither','both','all','each','every','before','after','ago','later','soon','now','then','here','there','everywhere','somewhere','anywhere','nowhere','up','down','in','out','on','off','over','under','again','once','twice','back','forward','ahead','behind','above','below','near','far','close','away','together','apart','alone','especially','particularly','specifically','generally','normally','typically','actually','truly','certainly','surely','probably','possibly','maybe','perhaps','likely','obviously','clearly','apparently','naturally','basically','essentially','literally','seriously','honestly','frankly','personally','fortunately','unfortunately','hopefully','thankfully','amazingly','surprisingly','importantly','significantly','remarkably','notably','mainly','mostly','partly','largely','widely','closely','deeply','highly','greatly','strongly','quickly','slowly','rapidly','gradually','suddenly','immediately','instantly','directly','easily','softly','loudly','quietly','silently','badly','well','better','best','worse','worst','fast','slow','early','late','long','short','far','near','daily','weekly','monthly','yearly','today','tomorrow','yesterday','tonight']),
  prep: new Set(['about','above','across','after','against','along','among','around','at','before','behind','below','beneath','beside','besides','between','beyond','but','by','concerning','despite','down','during','except','for','from','in','inside','into','like','near','of','off','on','onto','out','outside','over','past','regarding','round','since','through','throughout','till','to','toward','towards','under','underneath','until','unto','up','upon','with','within','without','according','due','owing','thanks']),
  conj: new Set(['and','but','or','nor','so','yet','for','because','since','as','if','unless','though','although','while','whereas','where','when','whenever','before','after','until','till','once','than','whether','either','neither','both','not','however','therefore','thus','hence','consequently','moreover','furthermore','additionally','otherwise','instead','meanwhile','nevertheless','nonetheless','still','besides','except','including']),
  art: new Set(['a','an','the'])
}

const POS_COLORS = { n: '#7ee787', v: '#79c0ff', adj: '#ffa657', adv: '#d2a8ff', pron: '#56d4dd', prep: '#ff7b72', conj: '#e3b341', art: '#8b949e', det: '#8b949e', int: '#ff7b72', num: '#79c0ff', modal: '#79c0ff', phr: '#56d4dd' }

const CONSONANTS = 'bcdfghjklmnpqrstvwxyz'
const VOWELS = 'aeiou'

function endsWithConsonant(word) {
  const w = word.toLowerCase().replace(/[^a-z]/g, '')
  return w.length > 0 && CONSONANTS.includes(w[w.length - 1])
}

function startsWithVowel(word) {
  const w = word.toLowerCase().replace(/[^a-z]/g, '')
  return w.length > 0 && VOWELS.includes(w[0])
}

function startsWithConsonant(word) {
  const w = word.toLowerCase().replace(/[^a-z]/g, '')
  return w.length > 0 && CONSONANTS.includes(w[0])
}

export function useWordPos() {
  function getWordPos(word) {
    const w = word.toLowerCase()
    for (const [pos, set] of Object.entries(POS_MAP)) {
      if (set.has(w)) return pos
    }
    if (/ly$/.test(w)) return 'adv'
    if (/tion$|ment$|ness$|ity$|ence$|ance$|er$|or$|ist$|ism$/.test(w)) return 'noun'
    if (/ful$|less$|ous$|ive$|able$|ible$|al$|ial$|ic$|ical$/.test(w)) return 'adj'
    return 'other'
  }

  function buildWordTokens(text) {
    if (!text) return ''
    const words = text.split(/\s+/)
    return words.map(w => {
      const clean = w.replace(/[^a-zA-Z'-]/g, '')
      if (clean.length <= 1) return w
      const pos = getWordPos(clean)
      return `<span class="wt wt-${pos}" data-word="${clean}">${w}</span>`
    }).join(' ')
  }

  function colorizeDefinition(text) {
    if (!text) return ''
    return text.replace(/^(n|v|adj|adv|pron|prep|conj|art|det|int|num|modal|phr)\b\.?/gim, (match, pos) => {
      const color = POS_COLORS[pos.toLowerCase()] || '#ffffff'
      return `<span style="color:${color};font-weight:700">${match}</span>`
    })
  }

  function buildIntonationHints(text) {
    if (!text) return ''
    const tokens = text.split(/(\s+|[.,!?;:])/)
    const hints = []
    let prevCleanWord = null
    for (let i = 0; i < tokens.length; i++) {
      const t = tokens[i]
      if (/^\s+$/.test(t)) { hints.push(' '); continue }
      if (/^[.,!?;:]$/.test(t)) {
        if (t === '?') hints.push(' <span class="ih ih-rise">↗</span>')
        else if (t === '.' || t === '!' || t === ';') hints.push(' <span class="ih ih-fall">↘</span>')
        else if (t === ',' || t === ':') hints.push(' <span class="ih ih-slight">↗</span>')
        else hints.push(' ')
        prevCleanWord = null
        continue
      }
      const clean = t.replace(/[^a-zA-Z'-]/g, '')
      if (clean.length <= 1) { hints.push(' '); prevCleanWord = null; continue }
      if (prevCleanWord && endsWithConsonant(prevCleanWord) && startsWithVowel(clean)) {
        hints.push('<span class="ih ih-link">⌣</span>')
      } else if (prevCleanWord && endsWithConsonant(prevCleanWord) && startsWithConsonant(clean)) {
        const lastChar = prevCleanWord[prevCleanWord.length - 1].toLowerCase()
        const firstChar = clean[0].toLowerCase()
        if (lastChar === firstChar) hints.push('<span class="ih ih-link">⌣</span>')
        else hints.push(' ')
      } else {
        hints.push(' ')
      }
      prevCleanWord = clean
    }
    return hints.join('')
  }

  return { POS_MAP, POS_COLORS, getWordPos, buildWordTokens, colorizeDefinition, buildIntonationHints }
}
