import {useEffect,useState} from 'react'
import {api,errorMessage} from '../api/client'
export function useCatalogue(paths){
 const [state,setState]=useState({data:null,error:'',loading:true});const [version,setVersion]=useState(0)
 useEffect(()=>{let active=true;Promise.all(paths.split(',').map(p=>api.get(p+'/'))).then(rs=>{if(active)setState({data:Object.fromEntries(paths.split(',').map((p,i)=>[p,rs[i].data])),error:'',loading:false})}).catch(e=>{if(active)setState({data:null,error:errorMessage(e),loading:false})});return()=>{active=false}},[paths,version])
 return {...state,reload:()=>{setState({data:null,error:'',loading:true});setVersion(v=>v+1)}}
}
