package org.tigris.subversion.subclipse.ui;

import java.lang.reflect.InvocationTargetException;
import java.net.URL;
import java.util.Collections;
import java.util.HashMap;
import java.util.LinkedHashSet;
import java.util.Map;
import java.util.Set;
import org.eclipse.core.resources.IResource;
import org.eclipse.jface.action.IAction;
import org.eclipse.team.core.TeamException;
import org.eclipse.ui.PlatformUI;
import org.tigris.subversion.subclipse.core.history.ILogEntry;
import org.tigris.subversion.subclipse.ui.actions.WorkbenchWindowAction;
import org.tigris.subversion.subclipse.ui.settings.ProjectProperties;

public class OpenBugUrlAction extends WorkbenchWindowAction {

  public OpenBugUrlAction() {}

  protected void execute(IAction action) throws InvocationTargetException, InterruptedException {
    Set<String> urls = new LinkedHashSet<>();
    Map<IResource, ProjectProperties> properties = new HashMap<>();
    for (Object item : selection.toArray()) {
      if (item instanceof ILogEntry entry) {
        try {
          Collections.addAll(urls, getIssueUrls(entry, properties));
        } catch (Exception e) {
          handle(e, null, null);
        }
      }
    }
    int i = 0;
    for (String url : urls) {
      try {
        PlatformUI.getWorkbench()
            .getBrowserSupport()
            .createBrowser("bugurlbrowser" + (i++))
            .openURL(new URL(url));
      } catch (Exception e) {
        handle(e, null, null);
      }
    }
  }

  private String[] getIssueUrls(ILogEntry entry, Map<IResource, ProjectProperties> properties)
      throws TeamException {
    if (entry.getResource() == null) return new String[0];
    IResource resource = entry.getResource().getResource();
    if (resource == null) return new String[0];
    // Most history rows refer to the same resource. Only read its properties once per selection.
    if (!properties.containsKey(resource)) {
      properties.put(resource, ProjectProperties.getProjectProperties(resource));
    }
    ProjectProperties project = properties.get(resource);
    return project == null ? new String[0] : project.getIssueLinks(entry.getComment()).getUrls();
  }

  @Override
  protected boolean needsToSaveDirtyEditors() {
    return false;
  }

  protected boolean isEnabled() throws TeamException {
    Map<IResource, ProjectProperties> properties = new HashMap<>();
    for (Object item : selection.toArray()) {
      if (item instanceof ILogEntry entry && getIssueUrls(entry, properties).length > 0) return true;
    }
    return false;
  }
}
