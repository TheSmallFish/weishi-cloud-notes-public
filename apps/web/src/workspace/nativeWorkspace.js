export const workspaceQuery = new URLSearchParams(location.search)
export const embeddedWorkspace = workspaceQuery.get('embedded') === '1'
export const nativeDesktopWorkspace = embeddedWorkspace && workspaceQuery.get('device') === 'desktop'

export function nativeWorkspaceAction(action) {
  if (!embeddedWorkspace || location.pathname !== '/workspace' || workspaceQuery.has('native_action')) return false
  location.replace('/workspace?embedded=1&native_action=' + encodeURIComponent(action))
  return true
}
