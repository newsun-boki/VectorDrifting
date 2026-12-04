// Loss is a normalized RGB objective. 0.001 corresponds to an error of 0.1%.
export function stopReason(iteration,loss,limit=Infinity,tolerance=.001){
 if(loss<tolerance)return 'error-target';
 if(iteration>=limit)return 'step-limit';
 return null;
}
