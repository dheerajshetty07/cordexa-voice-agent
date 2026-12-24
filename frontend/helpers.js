// Pure helpers, kept apart from the page so Node can test them.
(function (root) {
    const DAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];

    function formatDuration(ms) {
        const seconds = Math.max(0, Math.floor(ms / 1000));
        return `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, '0')}`;
    }

    // Index into the days printed on the card, or -1 if none is mentioned.
    function findDay(text) {
        const match = /\b(mon|tues?|wed(?:nes)?|thu(?:rs)?|fri|sat(?:ur)?)(?:day)?\b/i.exec(text || '');
        return match ? DAYS.findIndex((day) => match[1].toLowerCase().startsWith(day.toLowerCase())) : -1;
    }

    // What went wrong and what to do about it. `mic: true` means the call can
    // still go ahead without a microphone.
    const PROBLEMS = {
        micBlocked: { mic: true, title: 'Your microphone is blocked', text: 'Allow it from the icon next to the web address, then call again.' },
        micMissing: { mic: true, title: 'No microphone found', text: 'Plug one in and call again, or carry on without it.' },
        micBusy: { mic: true, title: 'Your microphone is in use', text: 'Close other apps that are using it, such as a video call, then call again.' },
        micUnsupported: { mic: true, title: 'This page can’t use a microphone', text: 'Open it over https, or in a current version of Chrome, Edge, Safari or Firefox.' },
        rateLimited: { title: 'Too many calls in a row', text: 'Wait a minute, then call again.' },
        connection: { title: 'The call didn’t connect', text: 'Check your internet connection, then call again.' },
        noAnswer: { title: 'Maya didn’t pick up', text: 'She may be busy with other calls. Try again in a moment.' },
        dropped: { title: 'The connection dropped', text: 'Check your internet connection, then call again.' },
        ended: { title: 'The call has ended', text: 'Maya left the call. Calls stop after 10 minutes, and you can call again now.' },
    };

    function problemFor(error) {
        const byName = {
            NotAllowedError: 'micBlocked',
            SecurityError: 'micBlocked',
            NotFoundError: 'micMissing',
            OverconstrainedError: 'micMissing',
            NotReadableError: 'micBusy',
            AbortError: 'micBusy',
        };
        const code = (error && (PROBLEMS[error.message] ? error.message : byName[error.name])) || 'connection';
        return { code, ...PROBLEMS[code] };
    }

    const api = { formatDuration, findDay, problemFor };
    if (typeof module !== 'undefined' && module.exports) module.exports = api;
    else root.CallHelpers = api;
})(typeof window === 'undefined' ? globalThis : window);
