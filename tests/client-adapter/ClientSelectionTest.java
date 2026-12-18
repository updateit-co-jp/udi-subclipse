package org.tigris.subversion.subclipse.ui;

import java.io.File;
import java.lang.reflect.Field;
import java.lang.reflect.InvocationHandler;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.util.LinkedHashMap;
import java.util.Locale;
import java.util.Map;
import org.tigris.subversion.clientadapter.Activator;
import org.tigris.subversion.clientadapter.ISVNClientWrapper;
import org.tigris.subversion.subclipse.core.SVNClientManager;
import org.tigris.subversion.subclipse.core.SVNException;
import org.tigris.subversion.subclipse.core.SVNProviderPlugin;
import org.tigris.subversion.svnclientadapter.ISVNClientAdapter;
import org.tigris.subversion.svnclientadapter.SVNClientException;

/** Tests the production client entry points with test-only registration and no JNI. */
public class ClientSelectionTest {
  private static File configDirectory;
  private static SVNClientManager activeManager;
  private static boolean shared = true;
  private static boolean failSetup;
  private static boolean failCleanup;
  private static int releases;

  private static void checkOutsideManagerMonitor() {
    check(!Thread.holdsLock(activeManager), "SVN client calls must not hold the manager monitor");
  }

  private static final ISVNClientAdapter CLIENT =
      (ISVNClientAdapter)
          Proxy.newProxyInstance(
              ClientSelectionTest.class.getClassLoader(),
              new Class<?>[] {ISVNClientAdapter.class},
              new InvocationHandler() {
                public Object invoke(Object proxy, Method method, Object[] args)
                    throws SVNClientException {
                  checkOutsideManagerMonitor();
                  if ("getAdminDirectoryName".equals(method.getName())) return ".svn";
                  if ("isThreadsafe".equals(method.getName())) return Boolean.valueOf(shared);
                  if ("dispose".equals(method.getName())) {
                    releases++;
                    if (failCleanup) throw new IllegalStateException("cleanup failed");
                    return null;
                  }
                  if ("setConfigDirectory".equals(method.getName())) {
                    if (failSetup) throw new SVNClientException("invalid configuration");
                    configDirectory = (File) args[0];
                    return null;
                  }
                  throw new AssertionError("Unexpected SVN operation: " + method);
                }
              });

  private enum Kind implements ISVNClientWrapper {
    UNAVAILABLE, BAD_PROBE, BAD_CREATION, EMPTY, OWNED, READY, SVN_KIT, FATAL, LEGACY;

    int calls;

    public boolean isAvailable() {
      checkOutsideManagerMonitor();
      if (this == SVN_KIT) throw new AssertionError("SVNKit availability must not be checked");
      if (this == BAD_PROBE) throw new NoClassDefFoundError("missing API");
      return this != UNAVAILABLE;
    }

    public ISVNClientAdapter getAdapter() {
      checkOutsideManagerMonitor();
      calls++;
      if (this == UNAVAILABLE || this == SVN_KIT) throw new AssertionError(name());
      if (this == BAD_CREATION) throw new UnsatisfiedLinkError("missing JNI");
      if (this == FATAL) throw new AssertionError("propagate");
      return this == EMPTY ? null : CLIENT;
    }

    public String getAdapterID() { return this == SVN_KIT ? "svnkit" : Activator.JAVAHL_CLIENT; }
    public String getVersionString() {
      if (this == LEGACY) return "1.8.10";
      if (this == READY) return "1.8.11";
      return null;
    }
    public String getLoadErrors() { return ""; }
    public String getDisplayName() { return name(); }
    public void setDisplayName(String name) {}
  }

  private static void check(boolean result, String message) {
    if (!result) throw new AssertionError(message);
  }

  private static void checkBlocked(SVNClientManager manager) throws Exception {
    try {
      manager.getSVNClient();
      throw new AssertionError("SVN operations must be blocked without JavaHL");
    } catch (SVNException e) {
      String message = e.getStatus().getMessage();
      boolean japanese = "ja".equals(Locale.getDefault().getLanguage());
      check(message.contains("JavaHL"), "name the missing JavaHL dependency");
      check(message.contains(japanese ? "再起動" : "restart Eclipse"), "show installation guidance");
      check(message.contains(japanese ? "エラー・ログ" : "Error Log"), "name the diagnostic log");
    }
  }

  private static void setField(Class<?> owner, Object receiver, String name, Object value)
      throws Exception {
    Field field = owner.getDeclaredField(name);
    field.setAccessible(true);
    field.set(receiver, value);
  }

  public static void main(String[] args) throws Exception {
    Activator plugin = new Activator();
    Map<String, ISVNClientWrapper> providers = new LinkedHashMap<String, ISVNClientWrapper>();
    setField(Activator.class, plugin, "wrappers", providers);
    setField(Activator.class, null, "plugin", plugin);
    new SVNProviderPlugin();
    SVNClientManager manager = new SVNClientManager();
    activeManager = manager;

    checkBlocked(manager);
    providers.put("svnkit", Kind.SVN_KIT);
    manager.setSvnClientInterface("svnkit"); // A stale selection must not change the backend.
    check(Activator.JAVAHL_CLIENT.equals(manager.getSvnClientInterface()), "ignore stale setting");
    check(plugin.getClientAdapter("svnkit") == null, "explicit SVNKit is disabled");
    check(plugin.getClientAdapter(null) == null, "automatic selection never uses SVNKit");
    check(plugin.getAllClientWrappers().length == 0, "legacy enumeration must not offer SVNKit");
    checkBlocked(manager);

    for (Kind broken : new Kind[] {Kind.UNAVAILABLE, Kind.BAD_PROBE, Kind.BAD_CREATION, Kind.EMPTY}) {
      providers.put(Activator.JAVAHL_CLIENT, broken);
      checkBlocked(manager);
    }
    check(Kind.UNAVAILABLE.calls == 0, "do not construct an unavailable adapter");
    check(Kind.BAD_CREATION.calls == 1, "attempt native creation exactly once");

    providers.put(Activator.JAVAHL_CLIENT, Kind.FATAL);
    try {
      manager.getSVNClient();
      throw new AssertionError("unrelated error was swallowed");
    } catch (AssertionError e) {
      if (!"propagate".equals(e.getMessage())) throw e;
    }

    providers.put(Activator.JAVAHL_CLIENT, Kind.OWNED);
    manager.setConfigDir(new File("test-config-invalid"));
    shared = false;
    failSetup = true;
    for (int attempt = 1; attempt <= 2; attempt++) {
      failCleanup = attempt == 2;
      try {
        manager.getSVNClient();
        throw new AssertionError("did not reject an invalid configuration");
      } catch (SVNException expected) {
        check(expected.getStatus().getMessage().contains("invalid configuration"), "report setup");
        Throwable[] suppressed = expected.getSuppressed();
        check(suppressed.length == (failCleanup ? 1 : 0), "record cleanup failure if present");
        if (failCleanup) {
          check(suppressed[0] instanceof IllegalStateException
              && "cleanup failed".equals(suppressed[0].getMessage()), "report cleanup failure");
        }
      }
      check(releases == attempt, "dispose the unassigned client exactly once after setup failure");
    }
    failSetup = false;
    failCleanup = false;
    ISVNClientAdapter owned = manager.getSVNClient();
    check(owned == CLIENT && releases == 2 && Kind.OWNED.calls == 3, "retry with a new client");
    manager.returnSVNClient(owned);
    check(releases == 3, "normal client disposal belongs to the caller");

    shared = true;
    providers.put(Activator.JAVAHL_CLIENT, Kind.READY);
    File first = new File("test-config-one");
    manager.setConfigDir(first);
    check(plugin.getAllClientWrappers().length == 1, "only JavaHL offered");
    check(manager.getSVNClient() == CLIENT && first.equals(configDirectory), "JavaHL initialized");
    File next = new File("test-config-two");
    manager.setConfigDir(next);
    check(manager.getSVNClient() == CLIENT && next.equals(configDirectory), "refresh cached config");
    check(Kind.READY.calls == 1 && Kind.SVN_KIT.calls == 0, "no replacement client created");

    manager.returnSVNClient(CLIENT);
    check(releases == 3, "never dispose the shared client");

    check(!Preferences.requiresPasswordStoreWorkaround(null), "missing JavaHL");
    check(!Preferences.requiresPasswordStoreWorkaround(Kind.EMPTY), "unknown version");
    check(Preferences.requiresPasswordStoreWorkaround(Kind.LEGACY), "JavaHL 1.8.10");
    check(!Preferences.requiresPasswordStoreWorkaround(Kind.READY), "JavaHL 1.8.11");
    System.out.println("JavaHL-only client and diagnostic checks passed (" + Locale.getDefault() + ").");
  }
}
