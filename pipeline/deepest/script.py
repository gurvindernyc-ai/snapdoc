# Hadal Stories Ep13 narration (bm_george). Every claim is in research.md (2026-12-28 weekly fact-check table).
SCENES = [
 ('s01', "In 1965, the United States Navy lost a hydrogen bomb, in water almost five kilometres deep. It has never been found."),
 ('s02', "It is not the only thing we have left down there. Our submarines, our rockets, our warships and our rubbish now reach almost the very bottom of the ocean. So let's go down, and find the deepest of them all."),
 ('s03', "Two and a half kilometres. In April 1963, the nuclear submarine U S S Thresher began deep diving tests, about three hundred and fifty kilometres east of Cape Cod. It never came back up. All one hundred and twenty-nine people aboard were lost."),
 ('s04', "Its wreckage lies about two thousand five hundred and sixty metres down. Its reactor is still there. For decades, the Navy went back to take samples. They found no evidence of radioactivity escaping from its fuel."),
 ('s05', "Five years later, U S S Scorpion was lost in the Atlantic with ninety-nine men. It lies more than three kilometres down, southwest of the Azores. It is widely reported to have carried two nuclear torpedoes. Officially, the details are still classified."),
 ('s06', "Three thousand eight hundred metres. The Titanic. For most people, this is what the deep ocean means. On our ladder, it is not even halfway down."),
 ('s07', "Just below it, at three thousand nine hundred metres, robots found the wreck of Air France flight 447 in 2011, almost two years after it vanished over the Atlantic. Its flight recorders were found, and lifted back to the surface."),
 ('s08', "Four thousand three hundred metres. In 2013, an expedition funded by Jeff Bezos raised pieces of giant F-1 rocket engines from the floor of the Atlantic. One serial number matched an engine that launched Apollo 11, the mission that put the first people on the Moon."),
 ('s09', "Four thousand nine hundred metres. Now, back to that bomb. On the fifth of December 1965, an A-4 Skyhawk jet rolled off an elevator of the aircraft carrier U S S Ticonderoga, and into the Pacific. The pilot, Douglas Webster, was never found. Neither was the plane, or the B43 hydrogen bomb it carried."),
 ('s10', "The sea there is about four thousand nine hundred metres deep. The public only learned about it in 1989, almost twenty-four years later. An official summary had said it happened more than five hundred miles from land. Navy documents later showed it was about eighty miles from Japan's Ryukyu Islands."),
 ('s11', "About six thousand metres. In April 1970, Apollo 13's lunar module, the craft that kept its crew alive, was sent back into the atmosphere over the South Pacific. On board was a small nuclear generator, fuelled with plutonium, meant to power experiments on the Moon."),
 ('s12', "Its fuel cask is believed to lie in the Tonga Trench, about six thousand metres down. Monitoring of the area found no release of plutonium. NASA has no plans to recover it."),
 ('s13', "Six and a half kilometres. Off the Philippines lie two American warships, sunk in the same battle in October 1944. U S S Johnston, at six thousand four hundred and fifty-six metres. And U S S Samuel B. Roberts, at six thousand eight hundred and sixty-five metres. The deepest shipwreck ever found. Ninety-eight percent of the ocean floor is shallower than this."),
 ('s14', "Then come the trenches. In May 2014, in the Kermadec Trench, northeast of New Zealand, the robot Nereus was exploring nine thousand nine hundred and ninety metres down, when it was lost. Scientists believe part of it imploded, under a pressure of up to sixteen thousand pounds per square inch. Pieces floated to the surface. The rest stayed down."),
 ('s15', "And near the very bottom of the Mariana Trench, ten thousand eight hundred and ninety-eight metres down: a plastic bag. It is the deepest piece of plastic debris ever recorded. The deepest point known in any ocean is only about thirty-seven metres deeper."),
 ('s16', "But the deepest thing we have left down there is not an object at all. In 2017, scientists published results on tiny crustaceans called amphipods, caught in the Mariana and Kermadec trenches, as deep as ten and a half kilometres. Their bodies held industrial pollutants called P C Bs."),
 ('s17', "In the Mariana Trench, the most contaminated were fifty times more polluted than crabs from paddy fields fed by one of China's most polluted rivers."),
 ('s18', "Two years later, the same team looked inside amphipods from six deep trenches for tiny fibres of plastic. In the Mariana Trench, every single animal they examined had some."),
 ('s19', "We have seen only a tiny fraction of the deep seafloor. But everywhere we look, even at the very bottom, something of ours got there first."),
]

# Spoken text above (fed to Kokoro). Captions use the written forms below.
CAPFIX = [("U S S ", "USS "), ("P C Bs", "PCBs"), ("one hundred and twenty-nine", "129"), ("two thousand five hundred and sixty metres", "2,560 metres"),
 ("three hundred and fifty kilometres", "350 kilometres"), ("ninety-nine", "99"), ("Three thousand eight hundred metres", "3,800 metres"),
 ("three thousand nine hundred metres", "3,900 metres"), ("Four thousand three hundred metres", "4,300 metres"), ("Four thousand nine hundred metres", "4,900 metres"),
 ("four thousand nine hundred metres", "4,900 metres"), ("five hundred miles", "500 miles"), ("eighty miles", "80 miles"), ("twenty-four years", "24 years"),
 ("About six thousand metres", "About 6,000 metres"), ("about six thousand metres", "about 6,000 metres"), ("six thousand four hundred and fifty-six metres", "6,456 metres"),
 ("six thousand eight hundred and sixty-five metres", "6,865 metres"), ("Ninety-eight percent", "98%"), ("nine thousand nine hundred and ninety metres", "9,990 metres"),
 ("sixteen thousand pounds per square inch", "16,000 psi"), ("ten thousand eight hundred and ninety-eight metres", "10,898 metres"), ("thirty-seven metres", "37 metres"),
 ("fifty times", "50 times"), ("Two and a half kilometres", "2.5 kilometres"), ("Six and a half kilometres", "6.5 kilometres"), ("ten and a half kilometres", "10.5 kilometres"),
 ("the fifth of December 1965", "5 December 1965"), ("F-1", "F-1"), ("five kilometres", "5 kilometres"), ("three kilometres", "3 kilometres"), ("six deep trenches", "6 deep trenches")]
def caption_text(s):
    for a, b in CAPFIX: s = s.replace(a, b)
    return s
SAY = [("F-1", "F one"), ("A-4", "A four"), ("B43", "B forty-three"), ("flight 447", "flight four four seven"), ("Apollo 11", "Apollo eleven"), ("Apollo 13's", "Apollo thirteen's")]
def spoken(s):
    for a, b in SAY: s = s.replace(a, b)
    return s
