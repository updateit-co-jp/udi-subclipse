/**
 * ***************************************************************************** Copyright (c) 2003,
 * 2006 Subclipse project and others. All rights reserved. This program and the accompanying
 * materials are made available under the terms of the Eclipse Public License v1.0 which accompanies
 * this distribution, and is available at http://www.eclipse.org/legal/epl-v10.html
 *
 * <p>Contributors: Subclipse project committers - initial API and implementation
 * ****************************************************************************
 */
package org.tigris.subversion.subclipse.ui;

import java.io.File;
import org.eclipse.core.runtime.IStatus;
import org.eclipse.core.runtime.Platform;
import org.eclipse.jface.dialogs.MessageDialog;
import org.eclipse.jface.preference.IPreferenceStore;
import org.eclipse.jface.util.IPropertyChangeListener;
import org.eclipse.jface.util.PropertyChangeEvent;
import org.eclipse.swt.widgets.Display;
import org.tigris.subversion.clientadapter.Activator;
import org.tigris.subversion.clientadapter.ISVNClientWrapper;
import org.tigris.subversion.subclipse.core.SVNClientManager;
import org.tigris.subversion.subclipse.core.SVNProviderPlugin;
import org.tigris.subversion.subclipse.ui.dialogs.UnsupportedPasswordStoresDialog;

/** Initializes preferences and updates markers when preferences are changed */
public class Preferences implements IPropertyChangeListener {

  private IPreferenceStore store;

  public Preferences(IPreferenceStore store) {
    this.store = store;
    store.addPropertyChangeListener(this);
  }

  /**
   * Initializes various options by using the values from the preferences. To be called during
   * plugin initialization.
   */
  public void initializeFromSettings() {
    setSvnClientConfigDir(store.getString(ISVNUIConstants.PREF_SVNCONFIGDIR));
    setSvnChangePathOnDemand(store.getBoolean(ISVNUIConstants.PREF_FETCH_CHANGE_PATH_ON_DEMAND));
  }

  /**
   * set the svn client config dir
   *
   * @param configDir
   */
  private void setSvnClientConfigDir(String configDir) {
    if (!SVNUIPlugin.TEST_MODE
        && Activator.getDefault() != null
        && Platform.OS_LINUX.equals(Platform.getOS())
        && !SVNUIPlugin.getPlugin()
            .getDialogSettings()
            .getBoolean(UnsupportedPasswordStoresDialog.SETTING_DO_NOT_SHOW_AGAIN)
        && requiresPasswordStoreWorkaround(
            Activator.getDefault().getClientWrapper(Activator.JAVAHL_CLIENT))
        && SVNUIPlugin.getPlugin().passwordStoresConfiguredOnLinux()) {
      Display.getDefault()
          .syncExec(
              new Runnable() {
                public void run() {
                  UnsupportedPasswordStoresDialog dialog =
                      new UnsupportedPasswordStoresDialog(Display.getDefault().getActiveShell());
                  if (dialog.open() == UnsupportedPasswordStoresDialog.OK) {
                    try {
                      SVNUIPlugin.getPlugin().clearPasswordStoresFromConfiguration(false);
                    } catch (Exception e) {
                      SVNUIPlugin.log(IStatus.ERROR, e.getMessage(), e);
                      MessageDialog.openError(
                          Display.getDefault().getActiveShell(),
                          Messages.Preferences_0,
                          e.getMessage());
                    }
                  } else {
                    SVNUIPlugin.getPlugin()
                        .getDialogSettings()
                        .put(
                            UnsupportedPasswordStoresDialog.SETTING_DO_NOT_SHOW_AGAIN,
                            dialog.isDoNotShowAgain());
                  }
                }
              });
    }

    SVNProviderPlugin plugin = SVNProviderPlugin.getPlugin();
    SVNClientManager svnClientManager = plugin.getSVNClientManager();
    if (configDir == null || "".equals(configDir)) { // $NON-NLS-1$
      svnClientManager.setConfigDir(null);
    } else {
      File configDirFile = new File(configDir);
      svnClientManager.setConfigDir(configDirFile);
    }
  }

  // A missing provider is not evidence of an affected JavaHL version.
  static boolean requiresPasswordStoreWorkaround(ISVNClientWrapper client) {
    if (client == null) return false;
    try {
      String version = client.getVersionString();
      return version != null
          && !new SvnVersion(version).isNewerThanOrEqualTo(SvnVersion.VERSION_1_8_11);
    } catch (NumberFormatException e) {
      SVNUIPlugin.log(IStatus.WARNING, Policy.bind("SVNPreferencePage.clientLoadFailed"), e);
    } catch (LinkageError e) {
      SVNUIPlugin.log(IStatus.WARNING, Policy.bind("SVNPreferencePage.clientLoadFailed"), e);
    }
    return false;
  }

  /** @see IPropertyChangeListener#propertyChange(PropertyChangeEvent) */
  public void propertyChange(PropertyChangeEvent event) {
    String property = event.getProperty();
    if (property == ISVNUIConstants.PREF_SVNCONFIGDIR) {
      String configDir = (String) event.getNewValue();
      setSvnClientConfigDir(configDir);
    }
    if (property == ISVNUIConstants.PREF_FETCH_CHANGE_PATH_ON_DEMAND) {
      boolean fetchChangePathOnDemand = ((Boolean) event.getNewValue()).booleanValue();
      setSvnChangePathOnDemand(fetchChangePathOnDemand);
    }
  }

  /** @param fetchChangePathOnDemand */
  private void setSvnChangePathOnDemand(boolean fetchChangePathOnDemand) {
    SVNProviderPlugin plugin = SVNProviderPlugin.getPlugin();
    SVNClientManager svnClientManager = plugin.getSVNClientManager();
    svnClientManager.setFetchChangePathOnDemand(fetchChangePathOnDemand);
  }
}
