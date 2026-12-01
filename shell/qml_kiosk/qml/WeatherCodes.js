.pragma library

/*
 * Open-Meteo's weather codes as emoji, by day and by night. Shared by the
 * weather tile and the lock screen, so both draw a condition the same way.
 */
var map = {
    "0":  { day: "☀\uFE0F",  night: "🌙" },
    "1":  { day: "🌤", night: "🌙" },
    "2":  { day: "⛅\uFE0F", night: "☁\uFE0F"  },
    "3":  { day: "☁\uFE0F",  night: "☁\uFE0F"  },
    "45": { day: "🌫", night: "🌫" },
    "48": { day: "🌫", night: "🌫" },
    "51": { day: "🌦", night: "🌧" },
    "53": { day: "🌦", night: "🌧" },
    "55": { day: "🌧", night: "🌧" },
    "56": { day: "🌨", night: "🌨" },
    "57": { day: "🌨", night: "🌨" },
    "61": { day: "🌦", night: "🌧" },
    "63": { day: "🌧", night: "🌧" },
    "65": { day: "🌧", night: "🌧" },
    "66": { day: "🌨", night: "🌨" },
    "67": { day: "🌨", night: "🌨" },
    "71": { day: "🌨", night: "🌨" },
    "73": { day: "❄\uFE0F",  night: "❄\uFE0F"  },
    "75": { day: "❄\uFE0F",  night: "❄\uFE0F"  },
    "77": { day: "🌨", night: "🌨" },
    "80": { day: "🌦", night: "🌧" },
    "81": { day: "🌧", night: "🌧" },
    "82": { day: "⛈\uFE0F", night: "⛈\uFE0F"  },
    "85": { day: "🌨", night: "🌨" },
    "86": { day: "❄\uFE0F",  night: "❄\uFE0F"  },
    "95": { day: "⛈\uFE0F", night: "⛈\uFE0F"  },
    "96": { day: "⛈\uFE0F", night: "⛈\uFE0F"  },
    "99": { day: "⛈\uFE0F", night: "⛈\uFE0F"  }
};

function glyph(code, isDay) {
    var e = map[String(Number(code))]
    if (!e) return "·"
    return isDay ? e.day : e.night
}

/*
 * The same codes as Tabler line icons, which take a colour: the lock screen
 * draws them white, readable on any picture, where some emoji (fog, rain)
 * come out dark grey.
 */
var lines = {
    "0":  { day: "sun",       night: "moon" },
    "1":  { day: "sun-low",   night: "moon-stars" },
    "2":  { day: "haze",      night: "haze-moon" },
    "3":  { day: "cloud",     night: "cloud" },
    "45": { day: "mist",      night: "mist" },
    "48": { day: "mist",      night: "mist" },
    "51": { day: "cloud-rain", night: "cloud-rain" },
    "53": { day: "cloud-rain", night: "cloud-rain" },
    "55": { day: "cloud-rain", night: "cloud-rain" },
    "56": { day: "cloud-snow", night: "cloud-snow" },
    "57": { day: "cloud-snow", night: "cloud-snow" },
    "61": { day: "cloud-rain", night: "cloud-rain" },
    "63": { day: "cloud-rain", night: "cloud-rain" },
    "65": { day: "cloud-rain", night: "cloud-rain" },
    "66": { day: "cloud-snow", night: "cloud-snow" },
    "67": { day: "cloud-snow", night: "cloud-snow" },
    "71": { day: "cloud-snow", night: "cloud-snow" },
    "73": { day: "cloud-snow", night: "cloud-snow" },
    "75": { day: "snowflake",  night: "snowflake" },
    "77": { day: "cloud-snow", night: "cloud-snow" },
    "80": { day: "cloud-rain", night: "cloud-rain" },
    "81": { day: "cloud-rain", night: "cloud-rain" },
    "82": { day: "cloud-storm", night: "cloud-storm" },
    "85": { day: "cloud-snow", night: "cloud-snow" },
    "86": { day: "snowflake",  night: "snowflake" },
    "95": { day: "cloud-bolt", night: "cloud-bolt" },
    "96": { day: "cloud-bolt", night: "cloud-bolt" },
    "99": { day: "cloud-bolt", night: "cloud-bolt" }
};

/** A Tabler name ("ti:…") for a code, for Glyph; a plain cloud when unknown. */
function icon(code, isDay) {
    var e = lines[String(Number(code))]
    return "ti:" + (e ? (isDay ? e.day : e.night) : "cloud")
}
