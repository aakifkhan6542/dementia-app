Spoken prompts
==============
By default the app speaks with the browser's own voice (English works almost everywhere;
Malayalam needs a Malayalam voice installed on the device).

To use your own recordings instead (recommended for Malayalam), put .mp3 files here:

    audio/en/<key>.mp3
    audio/ml/<key>.mp3

and list the keys you added in manifest.json, for example:

    { "en": ["hello", "eyes_instr"], "ml": ["hello", "eyes_instr"] }

A recording replaces the browser voice for that key. Keys that are spoken (wording is in static/i18n.js):

    hello          Welcome line (the name is not spoken when a recording is used)
    room_intro     "Let's check the room first."
    eyes_instr     Eye test instruction
    gaze_instr     Gaze test instruction
    gz_left  gz_mid  gz_right   Calibration prompts
    gz_calfail     Calibration needs repeating
    voice_instr    Voice test instruction
    v_ready        "Get ready. You will speak after the countdown."
    v_thanks       "Thank you. Time is up."
    fin_ok         "Thank you. The check-in is complete."
    q_no_face  q_glare  q_dark  q_bright  q_blurry   Picture hints during the tests
