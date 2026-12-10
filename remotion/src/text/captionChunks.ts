export type TimedWord={word:string;start_f:number;end_f:number;beat_id:string;scene_id:string;emphasis:boolean};
export type Phrase={words:TimedWord[];start_f:number;end_f:number};
export function chunkWords(words:TimedWord[],maxWordsOnScreen:number,maxChars:number):Phrase[]{
 const phrases:Phrase[]=[];let current:TimedWord[]=[];let chars=0;
 const flush=()=>{if(current.length){phrases.push({words:current,start_f:current[0].start_f-2,end_f:current.at(-1)!.end_f+6});current=[];chars=0;}};
 words.forEach((word,i)=>{if(current.length&&chars+word.word.length+1>maxChars)flush();current.push(word);chars+=word.word.length+1;const next=words[i+1];if(/[.!?,;:]$/.test(word.word)||current.length>=Math.max(1,maxWordsOnScreen)||!next||next.start_f-word.end_f>12||next.beat_id!==word.beat_id||next.scene_id!==word.scene_id)flush();});
 return phrases;
}

// Neighboring phrase windows can overlap. The newly spoken phrase takes over
// at its first word, so its first word is never delayed by the previous tail.
export function activePhrase(phrases:Phrase[],frame:number):Phrase|undefined{
 const candidates=phrases.filter(phrase=>frame>=phrase.start_f&&frame<phrase.end_f);
 return candidates.filter(phrase=>frame>=phrase.words[0].start_f).at(-1)??candidates[0];
}
