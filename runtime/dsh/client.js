// DeepSeek Harness gives its agent no tool that opens the side panel. This opens it: when a command
// of the conversation on screen printed the page `se` serves for an evaluation's result
// (superevolve/panel.py), that page opens in the browser tab beside it, once per evaluation.
window.__ModuleLoader__.load({
  id: '@superevolve/dsh-result-panel',
  factory() {
    // Only the page of `se`, on this computer: what any other command prints opens nothing.
    const PAGE = /http:\/\/127\.0\.0\.1:\d+\/console\/panel\.html\?key=[\w-]+&run=([\w-]+)&workspace_id=[\w-]+/
    const apply = (ctx) => {
      const since = Date.now()
      const opened = new Set()
      ctx.effect(() => {
        let leave = () => {}
        const follow = () => {
          leave()
          leave = () => {}
          const id = ctx.sidebarRight.mounted.getSnapshot()
          const source = id && ctx.sessions.binding(id)?.session.eventSource
          if (!source) return
          let read = 0
          const look = () => {
            const { entries } = source.getSnapshot()
            // Older pages are put in front: then all of it is looked at again.
            if (entries.length < read) read = 0
            for (const { event } of entries.slice(read)) {
              // What ran before the app started is history, not a result to show now.
              if (event?.type !== 'tool/result' || event.time < since) continue
              const [url, run] = JSON.stringify(event.data).match(PAGE) ?? []
              if (!run || opened.has(`${id} ${run}`)) continue
              opened.add(`${id} ${run}`)
              ctx.sidebarRight.openTabIn(id, 'browser', { params: { url } })
            }
            read = entries.length
          }
          look()
          leave = source.subscribe(look)
        }
        follow()
        const stop = ctx.sidebarRight.mounted.subscribe(follow)
        return () => {
          stop()
          leave()
        }
      }, 'superevolve-result-panel')
    }
    return { apply, inject: ['sessions', 'sidebarRight', 'sidebarRightTabs'] }
  },
})
