1. Comment garantir la coherence entre la topologie generee et les configs injectees, sachant que le remapping de ports s'applique aux deux independamment ?             

2. Que se passe-t-il si un switch physique utilise plus de 9 ports dans la topologie reelle ? Comment adapter l'infrastructure pour contourner cette limite hardware ?  

3. Le script suppose que les noms de switches dans LLDP correspondent exactement aux noms de fichiers configs. Comment gerer les cas ou le hostname differe de la convention de nommage ?   

4. Pourquoi encoder les configs en base64 plutot que de les laisser en texte brut dans le fichier UNL ?                                                                                     

5. Comment valider que la topologie virtuelle generee est fonctionnellement equivalente a l'infrastructure physique d'origine, au-dela de la simple verification LLDP ?    