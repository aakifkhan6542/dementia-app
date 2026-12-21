/* Check-in wording in English and Malayalam, and the spoken prompts.
   The Malayalam text should be read by a native speaker before real use. */
const L = {
  en: {
    s_welcome: 'Welcome', s_setup: 'Set-up', s_eyes: 'Eyes', s_gaze: 'Gaze', s_voice: 'Voice', s_finish: 'Finish',
    next: 'Next', back: 'Back', start: 'Start', stop: 'Stop', skip: 'Skip this test', leave: 'Leave check-in', results: 'See results',
    again: 'Do it again', cancel: 'Cancel', talk: 'Start talking', rerecord: 'Record again', allow: 'Allow camera and microphone',
    recheck: 'Check again', force: 'Continue anyway (the result will be less certain)', hear: 'Hear again', step_of: 'Step {n} of {m}',
    hello: 'Hello {name}. This takes about 10 minutes.',
    s_lang: 'Language', w_lang_t: 'Language tasks (4 min)', w_lang_d: 'Describe a second picture, name animals and retell a short story.',
    lang_intro: 'Three short speaking tasks. You can skip any of them.',
    sp_picture_b: 'Describe the picture', sp_fluency: 'Name animals', sp_recall: 'Retell a story',
    sp_picture_b_i: 'Look at the picture. Tell us what is happening, in your own words.',
    sp_fluency_i: 'Say the names of as many animals as you can. You have one minute. Start when the counting ends.',
    sp_recall_i: 'You will see and hear a short story. Then it will be hidden, and you tell it back in your own words.',
    sp_story_i: 'Read or listen to this story carefully.', sp_hide: 'Hide the story and retell it', sp_retell: 'Now tell the story back in your own words.',
    sp_finish: 'I am finished', sp_wait: 'Working out the words… this can take a minute.', sp_ok: 'Recorded', sp_skipped: 'Skipped',
    sp_skip_all: 'Skip all language tasks', sp_unavail_t: 'Speech-to-text is not installed on the server',
    sp_unavail_d: 'These tasks need it. Install faster-whisper (see the README), or skip this step.',
    sp_little_t: 'Very little speech was heard', sp_little_d: 'You can record again, or carry on.',
    sp_units: 'Named {n} of {m} things', sp_animals: '{n} different animals', sp_nostory: 'The story could not be loaded from the server.',
    sp_fixed: 'This task always lasts one minute.', sp_tasks_done: 'All language tasks are done or skipped.',
    w_eye_t: 'Eye test (1 min)', w_eye_d: 'Look at the screen and sit comfortably.',
    w_gaze_t: 'Eye task (1 to 2 min)', w_gaze_d: 'Follow a dot with your eyes.',
    w_voice_t: 'Voice task (1 min)', w_voice_d: 'Describe a picture in your own words.',
    w_privacy_t: 'Privacy', w_privacy: 'Camera pictures are analysed one at a time and are not saved. The voice recording is deleted right after analysis. Eye and face movement, including blinking, is measured while you do the tasks. Only numbers are kept.',
    w_consent: 'I understand that the camera and microphone are used during these tasks, and that eye and face movements, including blinking, are measured. I agree to take part.',
    voice_cam: 'Keep your face in front of the camera while you talk.',
    fin_debrief_t: 'About the camera', fin_debrief: 'While you described the picture, the camera also counted how often you blink and how open your eyes were. The instructions did not mention it, so that blinking stays natural. Camera pictures were not saved.',
    w_helper_t: 'Helpers are welcome', w_helper: 'A family member can sit beside {name}, but should not help with the tasks.',
    room_intro: 'Let’s check the room first.', room_sub: 'The browser will ask to use the camera and microphone. Press Allow. They are only used during the check-in.',
    glasses_q: 'Are you wearing glasses?', yes: 'Yes', no: 'No', glasses_tip: 'Keep your usual glasses on. You will see the screen better.',
    room_ok: 'The room looks good.', room_run: 'Checking the room…', room_dist: 'Sit about an arm’s length from the screen, with your whole face in view.',
    it_camera: 'Camera', it_light: 'Light', it_face: 'Face', it_glare: 'Glare on glasses', it_sound: 'Sound', it_server: 'Server',
    st_good: 'Good', st_fix: 'Fix this', st_check: 'Checking',
    m_cam_wait: 'Waiting for permission…', m_checking: 'Checking…', m_cam_ok: 'Camera is working', m_cam_bad: 'No picture from the camera',
    m_light_ok: 'Light is good', m_light_dark: 'Too dark. Turn on a light in front of you.', m_light_bright: 'Too bright. Avoid a window behind you.',
    m_face_ok: 'Your face is in view', m_face_no: 'Face not seen. Sit in front of the camera.',
    m_glare_ok: 'No glare', m_glare_bad: 'Glare on your glasses. Tilt the screen a little or move the lamp.', m_glare_na: 'Checked again during the test',
    m_sound_ok: 'The room is quiet', m_sound_bad: 'The room is noisy. Switch off TV or fans.',
    m_server_ok: 'Server is ready', m_server_bad: 'Not ready: {why}',
    e_blocked: 'Camera or microphone access was blocked. Click the lock icon in the address bar, allow both, and try again.', e_nodev: 'No camera or microphone was found.',
    eyes_instr: 'Look at the screen and sit comfortably for one minute.', eyes_ovl_idle: 'Press Start when you are ready', eyes_ovl_cal: 'Look at the camera',
    eyes_done: 'Eye test complete.', eyes_few_t: 'Not enough data', eyes_few: 'The test needs about a minute with your face in view. Please try again.',
    face_seen: 'Face seen', face_not: 'Face not seen', measuring: 'Measuring', calibrating: 'Calibrating',
    gaze_instr: 'Keep your head still and follow the dot with your eyes only.',
    gaze_s1: 'First, look at the dot on the left, the middle and the right, 3 seconds each.',
    gaze_s2: 'Then look at the + in the middle. When a dot appears on a side, look at it quickly, then come back to the middle.',
    gaze_s3: 'There are 10 rounds.', gaze_done: 'Gaze test complete.',
    gz_idle: 'Press Start when you are ready', gz_ready: 'Get ready: look at the dot', gz_mid: 'Look at the middle', gz_left: 'Look LEFT', gz_right: 'Look RIGHT',
    gz_dot: 'Look at the dot', gz_round: 'Round {n} of {m}', gz_cross: 'Look at the + in the middle', gz_calfail: 'That did not work. Keep your head still. We will try again…',
    gz_lost: 'Your face was lost during the test.', gz_recorded: '{n} rounds recorded', gz_calib: 'Calibrating', gz_round_chip: 'Round {n} of {m}',
    gz_few_t: 'Not enough rounds', gz_few_lost: 'The camera lost your face. Sit facing the camera in good light and try again.', gz_few: 'At least 5 rounds are needed. Please try again.',
    voice_instr: 'Look at the picture. Tell us what is happening, in your own words.',
    voice_sub: 'Press Start. You will have a 3 second countdown, then talk for about a minute. Pauses are fine. There are no right or wrong answers.',
    v_ready: 'Get ready. You will speak after the countdown.', v_count: 'Starting in {n}…', v_rec: 'Recording', v_quiet: 'Very quiet. Speak louder', v_good: 'Sound is good',
    v_upload: 'Uploading the recording…', v_wait: 'This takes up to a minute. Please keep this page open.', v_proc: 'Analysing…', v_done: 'Voice test complete.', v_thanks: 'Thank you. Time is up.',
    fin_ok: 'Thank you. The check-in is complete.',
    fin_unclear: 'Thank you. This result is not clear enough to show a level.', fin_unclear_t: 'Unclear result',
    fin_unclear_d: 'Please repeat the check-in in good light, with no glare on glasses, at a calm time of day.',
    fin_limited_t: 'Take this result gently', fin_limited: 'Something limited how exact this result is. The reasons are on the results page.', fin_none: 'The check-in ended without a score.', fin_none_t: 'No test was completed',
    fin_none_d: 'Every test was skipped or stopped early, so there is nothing to score. Try the check-in again.', fin_prep: 'Preparing your result…', fin_err: 'We could not prepare the result.', retry: 'Try again',
    q_no_face: 'Face not seen. Sit in front of the camera.', q_glare: 'Glare on your glasses. Tilt the screen a little.', q_dark: 'Too dark. Turn on a light in front of you.',
    q_bright: 'Too bright. Avoid a window behind you.', q_blurry: 'The picture is blurry. Wipe the camera and sit a little closer.',
    q_good: 'Picture quality: Good', q_fair: 'Picture quality: Fair', q_poor: 'Picture quality: Poor',
    q_poor_note: 'This result will not be counted. Fix the light or the glare, then do it again.', q_fair_note: 'The picture was only fair, so this result is less certain.',
    leave_confirm: 'Leave the check-in? Unfinished tests will be lost.', audio_on: 'Sound on', audio_off: 'Sound off', lang_label: 'Language',
    no_ml_voice: 'This device has no Malayalam voice, so Malayalam instructions are shown but not spoken. Install a Malayalam voice in your system settings, or add recorded audio files (see static/audio/README.txt).',
    score_word: 'score',
  },
  ml: {
    s_welcome: 'സ്വാഗതം', s_setup: 'ഒരുക്കം', s_eyes: 'കണ്ണ്', s_gaze: 'നോട്ടം', s_voice: 'ശബ്ദം', s_finish: 'അവസാനം',
    next: 'അടുത്തത്', back: 'പിന്നോട്ട്', start: 'ആരംഭിക്കുക', stop: 'നിർത്തുക', skip: 'ഈ പരിശോധന ഒഴിവാക്കുക', leave: 'പുറത്തുകടക്കുക', results: 'ഫലം കാണുക',
    again: 'വീണ്ടും ചെയ്യുക', cancel: 'റദ്ദാക്കുക', talk: 'സംസാരിച്ചു തുടങ്ങുക', rerecord: 'വീണ്ടും റെക്കോർഡ് ചെയ്യുക', allow: 'ക്യാമറയും മൈക്രോഫോണും അനുവദിക്കുക',
    recheck: 'വീണ്ടും പരിശോധിക്കുക', force: 'എന്നാലും തുടരുക (ഫലം അത്ര ഉറപ്പുണ്ടാകില്ല)', hear: 'വീണ്ടും കേൾക്കുക', step_of: 'ഘട്ടം {n} / {m}',
    hello: 'നമസ്കാരം, {name}. ഇതിന് ഏകദേശം 10 മിനിറ്റ് എടുക്കും.',
    s_lang: 'ഭാഷ', w_lang_t: 'ഭാഷാ പരിശോധന (4 മിനിറ്റ്)', w_lang_d: 'മറ്റൊരു ചിത്രം വിവരിക്കുക, മൃഗങ്ങളുടെ പേര് പറയുക, ഒരു ചെറിയ കഥ തിരികെ പറയുക.',
    lang_intro: 'മൂന്ന് ചെറിയ സംസാര പരിശോധനകൾ. ഏതും ഒഴിവാക്കാം.',
    sp_picture_b: 'ചിത്രം വിവരിക്കുക', sp_fluency: 'മൃഗങ്ങളുടെ പേര് പറയുക', sp_recall: 'കഥ തിരികെ പറയുക',
    sp_picture_b_i: 'ചിത്രത്തിലേക്ക് നോക്കുക. എന്താണ് നടക്കുന്നതെന്ന് നിങ്ങളുടെ വാക്കുകളിൽ പറയുക.',
    sp_fluency_i: 'നിങ്ങൾക്ക് അറിയാവുന്ന മൃഗങ്ങളുടെ പേരുകൾ പറയുക. ഒരു മിനിറ്റ് സമയമുണ്ട്. എണ്ണൽ കഴിഞ്ഞ ശേഷം തുടങ്ങുക.',
    sp_recall_i: 'ഒരു ചെറിയ കഥ കാണിക്കുകയും വായിച്ചുകേൾപ്പിക്കുകയും ചെയ്യും. പിന്നീട് അത് മറയ്ക്കും. അപ്പോൾ കഥ നിങ്ങളുടെ വാക്കുകളിൽ തിരികെ പറയുക.',
    sp_story_i: 'ഈ കഥ ശ്രദ്ധയോടെ വായിക്കുകയോ കേൾക്കുകയോ ചെയ്യുക.', sp_hide: 'കഥ മറച്ച് തിരികെ പറയുക', sp_retell: 'ഇനി കഥ നിങ്ങളുടെ വാക്കുകളിൽ തിരികെ പറയുക.',
    sp_finish: 'പറഞ്ഞു കഴിഞ്ഞു', sp_wait: 'വാക്കുകൾ തിരിച്ചറിയുകയാണ്… ഒരു മിനിറ്റ് വരെ എടുക്കാം.', sp_ok: 'റെക്കോർഡ് ചെയ്തു', sp_skipped: 'ഒഴിവാക്കി',
    sp_skip_all: 'എല്ലാ ഭാഷാ പരിശോധനകളും ഒഴിവാക്കുക', sp_unavail_t: 'ഈ സെർവറിൽ സംഭാഷണം എഴുത്താക്കി മാറ്റാനുള്ള സംവിധാനം ഇല്ല',
    sp_unavail_d: 'ഈ പരിശോധനകൾക്ക് അത് വേണം. README കാണുക, അല്ലെങ്കിൽ ഈ ഘട്ടം ഒഴിവാക്കുക.',
    sp_little_t: 'വളരെ കുറച്ച് സംസാരം മാത്രമേ കേട്ടുള്ളൂ', sp_little_d: 'വീണ്ടും റെക്കോർഡ് ചെയ്യാം, അല്ലെങ്കിൽ തുടരാം.',
    sp_units: '{m} കാര്യങ്ങളിൽ {n} എണ്ണം പറഞ്ഞു', sp_animals: '{n} വ്യത്യസ്ത മൃഗങ്ങൾ', sp_nostory: 'സെർവറിൽ നിന്ന് കഥ ലഭിച്ചില്ല.',
    sp_fixed: 'ഈ പരിശോധന എപ്പോഴും ഒരു മിനിറ്റ് ആണ്.', sp_tasks_done: 'എല്ലാ ഭാഷാ പരിശോധനകളും കഴിഞ്ഞു അല്ലെങ്കിൽ ഒഴിവാക്കി.',
    w_eye_t: 'കണ്ണ് പരിശോധന (1 മിനിറ്റ്)', w_eye_d: 'സ്ക്രീനിലേക്ക് നോക്കി സുഖമായി ഇരിക്കുക.',
    w_gaze_t: 'കണ്ണിന്റെ പരിശോധന (1–2 മിനിറ്റ്)', w_gaze_d: 'സ്ക്രീനിലെ വട്ടത്തെ കണ്ണുകൊണ്ട് പിന്തുടരുക.',
    w_voice_t: 'സംസാര പരിശോധന (1 മിനിറ്റ്)', w_voice_d: 'ചിത്രത്തിൽ കാണുന്നത് നിങ്ങളുടെ വാക്കുകളിൽ പറയുക.',
    w_privacy_t: 'സ്വകാര്യത', w_privacy: 'ക്യാമറ ചിത്രങ്ങൾ സൂക്ഷിക്കില്ല. ശബ്ദ റെക്കോർഡിംഗ് വിശകലനത്തിന് ശേഷം ഉടൻ ഇല്ലാതാക്കും. പരിശോധനകൾക്കിടെ കണ്ണിന്റെയും മുഖത്തിന്റെയും ചലനം, കണ്ണ് ചിമ്മുന്നത് ഉൾപ്പെടെ, അളക്കും. സംഖ്യകൾ മാത്രമേ സൂക്ഷിക്കൂ.',
    w_consent: 'ഈ പരിശോധനകളിൽ ക്യാമറയും മൈക്രോഫോണും ഉപയോഗിക്കുമെന്നും, കണ്ണിന്റെയും മുഖത്തിന്റെയും ചലനങ്ങൾ, കണ്ണ് ചിമ്മുന്നത് ഉൾപ്പെടെ, അളക്കുമെന്നും ഞാൻ മനസ്സിലാക്കുന്നു. പങ്കെടുക്കാൻ ഞാൻ സമ്മതിക്കുന്നു.',
    voice_cam: 'സംസാരിക്കുമ്പോൾ നിങ്ങളുടെ മുഖം ക്യാമറയ്ക്ക് മുന്നിൽ വയ്ക്കുക.',
    fin_debrief_t: 'ക്യാമറയെക്കുറിച്ച്', fin_debrief: 'ചിത്രം വിവരിക്കുമ്പോൾ നിങ്ങൾ എത്ര തവണ കണ്ണ് ചിമ്മുന്നുവെന്നും കണ്ണുകൾ എത്ര തുറന്നിരിക്കുന്നുവെന്നും ക്യാമറ അളന്നു. കണ്ണ് ചിമ്മുന്നത് സ്വാഭാവികമായി നടക്കാൻ വേണ്ടിയാണ് നിർദേശങ്ങളിൽ ഇത് പറയാതിരുന്നത്. ക്യാമറ ചിത്രങ്ങൾ സൂക്ഷിച്ചിട്ടില്ല.',
    w_helper_t: 'സഹായിക്കാൻ ആളുണ്ടാകാം', w_helper: 'കുടുംബാംഗത്തിന് {name} ന്റെ അടുത്ത് ഇരിക്കാം, പക്ഷേ ടാസ്കുകളിൽ സഹായിക്കരുത്.',
    room_intro: 'ആദ്യം മുറി പരിശോധിക്കാം.', room_sub: 'ക്യാമറയും മൈക്രോഫോണും ഉപയോഗിക്കാൻ ബ്രൗസർ അനുമതി ചോദിക്കും. “അനുവദിക്കുക” അമർത്തുക. പരിശോധനയ്ക്കിടെ മാത്രമേ ഇവ ഉപയോഗിക്കൂ.',
    glasses_q: 'കണ്ണട ധരിച്ചിട്ടുണ്ടോ?', yes: 'ഉണ്ട്', no: 'ഇല്ല', glasses_tip: 'സാധാരണ ഉപയോഗിക്കുന്ന കണ്ണട ധരിച്ചുതന്നെ ഇരിക്കുക. സ്ക്രീൻ നന്നായി കാണാം.',
    room_ok: 'മുറി നല്ലതാണ്.', room_run: 'മുറി പരിശോധിക്കുന്നു…', room_dist: 'സ്ക്രീനിൽ നിന്ന് ഒരു കൈ അകലത്തിൽ, മുഖം മുഴുവൻ കാണുന്ന വിധം ഇരിക്കുക.',
    it_camera: 'ക്യാമറ', it_light: 'വെളിച്ചം', it_face: 'മുഖം', it_glare: 'കണ്ണടയിലെ തിളക്കം', it_sound: 'ശബ്ദം', it_server: 'സെർവർ',
    st_good: 'നല്ലത്', st_fix: 'ശരിയാക്കുക', st_check: 'പരിശോധിക്കുന്നു',
    m_cam_wait: 'അനുമതിക്കായി കാത്തിരിക്കുന്നു…', m_checking: 'പരിശോധിക്കുന്നു…', m_cam_ok: 'ക്യാമറ പ്രവർത്തിക്കുന്നു', m_cam_bad: 'ക്യാമറയിൽ നിന്ന് ചിത്രം കിട്ടുന്നില്ല',
    m_light_ok: 'വെളിച്ചം നല്ലതാണ്', m_light_dark: 'വെളിച്ചം കുറവാണ്. മുന്നിൽ ഒരു ലൈറ്റ് ഇടുക.', m_light_bright: 'വെളിച്ചം വളരെ കൂടുതലാണ്. പിന്നിലെ ജനാല ഒഴിവാക്കുക.',
    m_face_ok: 'മുഖം കാണാം', m_face_no: 'മുഖം കാണുന്നില്ല. ക്യാമറയ്ക്ക് മുന്നിൽ ഇരിക്കുക.',
    m_glare_ok: 'തിളക്കമില്ല', m_glare_bad: 'കണ്ണടയിൽ തിളക്കമുണ്ട്. സ്ക്രീൻ ചെറുതായി ചരിക്കുക അല്ലെങ്കിൽ വിളക്ക് മാറ്റുക.', m_glare_na: 'പരിശോധനയ്ക്കിടെ വീണ്ടും നോക്കും',
    m_sound_ok: 'മുറി ശാന്തമാണ്', m_sound_bad: 'ശബ്ദം കൂടുതലാണ്. ടിവിയും ഫാനും ഓഫ് ചെയ്യുക.',
    m_server_ok: 'സെർവർ തയ്യാറാണ്', m_server_bad: 'തയ്യാറല്ല: {why}',
    e_blocked: 'ക്യാമറയ്ക്കോ മൈക്രോഫോണിനോ അനുമതി ലഭിച്ചില്ല. വിലാസ ബാറിലെ പൂട്ടിന്റെ ചിഹ്നം അമർത്തി രണ്ടും അനുവദിച്ച ശേഷം വീണ്ടും ശ്രമിക്കുക.', e_nodev: 'ക്യാമറയോ മൈക്രോഫോണോ കണ്ടെത്തിയില്ല.',
    eyes_instr: 'ഒരു മിനിറ്റ് സ്ക്രീനിലേക്ക് നോക്കി സുഖമായി ഇരിക്കുക.', eyes_ovl_idle: 'തയ്യാറാകുമ്പോൾ “ആരംഭിക്കുക” അമർത്തുക', eyes_ovl_cal: 'ക്യാമറയിലേക്ക് നോക്കുക',
    eyes_done: 'കണ്ണ് പരിശോധന കഴിഞ്ഞു.', eyes_few_t: 'വിവരങ്ങൾ പോരാ', eyes_few: 'ഈ പരിശോധനയ്ക്ക് ഏകദേശം ഒരു മിനിറ്റ് മുഖം കാണണം. വീണ്ടും ശ്രമിക്കുക.',
    face_seen: 'മുഖം കാണാം', face_not: 'മുഖം കാണുന്നില്ല', measuring: 'അളക്കുന്നു', calibrating: 'ഒരുക്കുന്നു',
    gaze_instr: 'തല അനക്കാതെ, കണ്ണുകൊണ്ട് മാത്രം വട്ടത്തെ പിന്തുടരുക.',
    gaze_s1: 'ആദ്യം ഇടത്, നടുവിൽ, വലത് എന്നിവിടങ്ങളിലെ വട്ടത്തിലേക്ക് 3 സെക്കൻഡ് വീതം നോക്കുക.',
    gaze_s2: 'പിന്നെ നടുവിലെ + ലേക്ക് നോക്കുക. വശത്ത് വട്ടം വരുമ്പോൾ പെട്ടെന്ന് അതിലേക്ക് നോക്കി, വീണ്ടും നടുവിലേക്ക് മടങ്ങുക.',
    gaze_s3: 'ആകെ 10 തവണയുണ്ട്.', gaze_done: 'നോട്ട പരിശോധന കഴിഞ്ഞു.',
    gz_idle: 'തയ്യാറാകുമ്പോൾ “ആരംഭിക്കുക” അമർത്തുക', gz_ready: 'തയ്യാറാകൂ: വട്ടത്തിലേക്ക് നോക്കുക', gz_mid: 'നടുവിലേക്ക് നോക്കുക', gz_left: 'ഇടത്തേക്ക് നോക്കുക', gz_right: 'വലത്തേക്ക് നോക്കുക',
    gz_dot: 'വട്ടത്തിലേക്ക് നോക്കുക', gz_round: 'തവണ {n} / {m}', gz_cross: 'നടുവിലെ + ലേക്ക് നോക്കുക', gz_calfail: 'ശരിയായില്ല. തല അനക്കാതെ ഇരിക്കുക. വീണ്ടും ശ്രമിക്കാം…',
    gz_lost: 'പരിശോധനയ്ക്കിടെ മുഖം നഷ്ടമായി.', gz_recorded: '{n} തവണ രേഖപ്പെടുത്തി', gz_calib: 'ഒരുക്കുന്നു', gz_round_chip: 'തവണ {n} / {m}',
    gz_few_t: 'തവണകൾ പോരാ', gz_few_lost: 'ക്യാമറയ്ക്ക് മുഖം നഷ്ടമായി. നല്ല വെളിച്ചത്തിൽ ക്യാമറയ്ക്ക് അഭിമുഖമായി ഇരുന്ന് വീണ്ടും ശ്രമിക്കുക.', gz_few: 'കുറഞ്ഞത് 5 തവണ വേണം. വീണ്ടും ശ്രമിക്കുക.',
    voice_instr: 'ചിത്രത്തിലേക്ക് നോക്കുക. എന്താണ് നടക്കുന്നതെന്ന് നിങ്ങളുടെ വാക്കുകളിൽ പറയുക.',
    voice_sub: '“ആരംഭിക്കുക” അമർത്തുക. 3 സെക്കൻഡ് എണ്ണിയ ശേഷം ഏകദേശം ഒരു മിനിറ്റ് സംസാരിക്കുക. ഇടയ്ക്ക് നിർത്തിയാലും കുഴപ്പമില്ല. ശരിയോ തെറ്റോ ഇല്ല.',
    v_ready: 'തയ്യാറാകൂ. എണ്ണൽ കഴിഞ്ഞ ശേഷം സംസാരിക്കുക.', v_count: '{n} സെക്കൻഡിൽ തുടങ്ങും…', v_rec: 'റെക്കോർഡ് ചെയ്യുന്നു', v_quiet: 'ശബ്ദം വളരെ കുറവാണ്. ഉച്ചത്തിൽ സംസാരിക്കുക', v_good: 'ശബ്ദം നല്ലതാണ്',
    v_upload: 'റെക്കോർഡിംഗ് അയയ്ക്കുന്നു…', v_wait: 'ഇതിന് ഒരു മിനിറ്റ് വരെ എടുക്കും. ഈ പേജ് തുറന്നിടുക.', v_proc: 'വിശകലനം ചെയ്യുന്നു…', v_done: 'സംസാര പരിശോധന കഴിഞ്ഞു.', v_thanks: 'നന്ദി. സമയം കഴിഞ്ഞു.',
    fin_ok: 'നന്ദി. പരിശോധന കഴിഞ്ഞു.',
    fin_unclear: 'നന്ദി. ഈ ഫലം ഒരു നില കാണിക്കാൻ മാത്രം വ്യക്തമല്ല.', fin_unclear_t: 'ഫലം വ്യക്തമല്ല',
    fin_unclear_d: 'നല്ല വെളിച്ചത്തിൽ, കണ്ണടയിൽ തിളക്കം ഇല്ലാതെ, ശാന്തമായ സമയത്ത് പരിശോധന വീണ്ടും ചെയ്യുക.',
    fin_limited_t: 'ഈ ഫലം ശ്രദ്ധയോടെ കാണുക', fin_limited: 'ഫലത്തിന്റെ കൃത്യത എന്തോ കാരണത്താൽ കുറഞ്ഞു. കാരണങ്ങൾ ഫല പേജിൽ ഉണ്ട്.', fin_none: 'സ്കോർ ലഭിക്കാതെ പരിശോധന അവസാനിച്ചു.', fin_none_t: 'ഒരു പരിശോധനയും പൂർത്തിയായില്ല',
    fin_none_d: 'എല്ലാ പരിശോധനകളും ഒഴിവാക്കുകയോ നേരത്തേ നിർത്തുകയോ ചെയ്തു, അതിനാൽ സ്കോർ ഇല്ല. വീണ്ടും ശ്രമിക്കുക.', fin_prep: 'ഫലം തയ്യാറാക്കുന്നു…', fin_err: 'ഫലം തയ്യാറാക്കാൻ കഴിഞ്ഞില്ല.', retry: 'വീണ്ടും ശ്രമിക്കുക',
    q_no_face: 'മുഖം കാണുന്നില്ല. ക്യാമറയ്ക്ക് മുന്നിൽ ഇരിക്കുക.', q_glare: 'കണ്ണടയിൽ തിളക്കമുണ്ട്. സ്ക്രീൻ ചെറുതായി ചരിക്കുക.', q_dark: 'വെളിച്ചം കുറവാണ്. മുന്നിൽ ഒരു ലൈറ്റ് ഇടുക.',
    q_bright: 'വെളിച്ചം വളരെ കൂടുതലാണ്. പിന്നിലെ ജനാല ഒഴിവാക്കുക.', q_blurry: 'ചിത്രം വ്യക്തമല്ല. ക്യാമറ തുടയ്ക്കുക, കുറച്ച് അടുത്തേക്ക് ഇരിക്കുക.',
    q_good: 'ചിത്രത്തിന്റെ നിലവാരം: നല്ലത്', q_fair: 'ചിത്രത്തിന്റെ നിലവാരം: ശരാശരി', q_poor: 'ചിത്രത്തിന്റെ നിലവാരം: മോശം',
    q_poor_note: 'ഈ ഫലം കണക്കിലെടുക്കില്ല. വെളിച്ചമോ തിളക്കമോ ശരിയാക്കി വീണ്ടും ചെയ്യുക.', q_fair_note: 'ചിത്രത്തിന്റെ നിലവാരം ശരാശരിയായിരുന്നു, അതിനാൽ ഈ ഫലം അത്ര ഉറപ്പുള്ളതല്ല.',
    leave_confirm: 'പരിശോധന നിർത്തി പുറത്തുകടക്കണോ? പൂർത്തിയാകാത്തവ നഷ്ടപ്പെടും.', audio_on: 'ശബ്ദം ഓൺ', audio_off: 'ശബ്ദം ഓഫ്', lang_label: 'ഭാഷ',
    no_ml_voice: 'ഈ ഉപകരണത്തിൽ മലയാളം ശബ്ദം ഇല്ല, അതിനാൽ മലയാളം നിർദേശങ്ങൾ എഴുതി കാണിക്കും, പക്ഷേ പറയില്ല. സിസ്റ്റം സെറ്റിംഗ്സിൽ മലയാളം ശബ്ദം ചേർക്കുക, അല്ലെങ്കിൽ റെക്കോർഡ് ചെയ്ത ഓഡിയോ ഫയലുകൾ ചേർക്കുക (static/audio/README.txt കാണുക).',
    score_word: 'സ്കോർ',
  },
};

const Lang = {
  get() { try { const v = localStorage.getItem('dapp.lang'); return v === 'ml' ? 'ml' : 'en'; } catch (e) { return 'en'; } },
  set(v) { try { localStorage.setItem('dapp.lang', v); } catch (e) { /* ignore */ } },
};
function t(key, vars) {
  const s = (L[Lang.get()] && L[Lang.get()][key]) || L.en[key] || key;
  return vars ? s.replace(/\{(\w+)\}/g, (m, k) => (vars[k] == null ? '' : vars[k])) : s;
}

/* Spoken prompts: a recorded file if one exists (static/audio/<lang>/<key>.mp3 and listed in
   manifest.json), otherwise the browser's own voice for that language. */
const Say = (() => {
  const synth = window.speechSynthesis || null;
  let manifest = { en: [], ml: [] }, voices = [], audio = null, timer = null;
  const prefOn = () => { try { return localStorage.getItem('dapp.audio') !== 'off'; } catch (e) { return true; } };
  function loadVoices() { voices = synth ? synth.getVoices() : []; }
  if (synth) { loadVoices(); synth.addEventListener && synth.addEventListener('voiceschanged', loadVoices); }
  fetch('/static/audio/manifest.json').then((r) => (r.ok ? r.json() : null)).then((m) => { if (m) manifest = Object.assign({ en: [], ml: [] }, m); }).catch(() => {});

  const pickVoice = (lang) => {
    const want = lang === 'ml' ? ['ml'] : ['en-in', 'en-gb', 'en-us', 'en'];
    for (const w of want) { const v = voices.find((x) => x.lang.toLowerCase().replace('_', '-').startsWith(w)); if (v) return v; }
    return null;
  };
  function stop() {
    clearTimeout(timer);
    if (synth) synth.cancel();
    if (audio) { try { audio.pause(); } catch (e) { /* ignore */ } audio = null; }
  }
  /** Speak a wording key. Resolves when finished (or straight away if nothing can be spoken). */
  function say(key, vars, raw) {
    return new Promise((resolve) => {
      stop();
      if (!prefOn()) return resolve();
      const lang = Lang.get();
      const done = () => { clearTimeout(timer); resolve(); };
      timer = setTimeout(done, 15000);
      const tts = () => {
        if (!synth || typeof SpeechSynthesisUtterance === 'undefined') return done();
        const voice = pickVoice(lang);
        if (lang === 'ml' && !voice) return done();            // never read Malayalam with an English voice
        const u = new SpeechSynthesisUtterance(raw != null ? raw : t(key, vars));
        u.lang = lang === 'ml' ? 'ml-IN' : (voice ? voice.lang : 'en-IN');
        if (voice) u.voice = voice;
        u.rate = 0.9;
        u.onend = done; u.onerror = done;
        synth.speak(u);
      };
      if (raw == null && (manifest[lang] || []).includes(key)) {
        audio = new Audio(`/static/audio/${lang}/${key}.mp3`);
        audio.onended = done; audio.onerror = tts;
        audio.play().catch(tts);
      } else tts();
    });
  }
  return {
    say, stop,
    /** Speak text that is not a wording key (the story comes from the server). Never uses a recording. */
    sayText: (text) => say('', null, text),
    enabled: prefOn,
    setEnabled(on) { try { localStorage.setItem('dapp.audio', on ? 'on' : 'off'); } catch (e) { /* ignore */ } if (!on) stop(); },
    /** True when Malayalam would be spoken by neither a recording nor a voice on this device. */
    mlMissing() { return Lang.get() === 'ml' && !pickVoice('ml') && !(manifest.ml || []).length; },
  };
})();
