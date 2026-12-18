package org.tigris.subversion.clientadapter;

import java.lang.reflect.InvocationHandler;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.util.Map;
import org.eclipse.core.runtime.IConfigurationElement;

public class JavaHLRegistrationTest {
  private static final String SVN_KIT = "org.tigris.subversion.clientadapter.svnkit.svnclient";
  private static final String BUNDLED = "jp.updateit.subclipse.javahl.client";
  private static final String JAVAHL = "org.tigris.subversion.clientadapter.javahl.svnclient";

  private static int upstreamLoads;

  private static IConfigurationElement config(
      final String id, final ISVNClientWrapper wrapper, final boolean failing) {
    return (IConfigurationElement)
        Proxy.newProxyInstance(
            JavaHLRegistrationTest.class.getClassLoader(),
            new Class<?>[] {IConfigurationElement.class},
            new InvocationHandler() {
              public Object invoke(Object proxy, Method method, Object[] args) {
                if ("getAttribute".equals(method.getName())) {
                  if ("id".equals(args[0])) return id;
                  if ("name".equals(args[0])) return "JavaHL (JNI)";
                }
                if ("createExecutableExtension".equals(method.getName())) {
                  if (SVN_KIT.equals(id)) throw new AssertionError("SVNKit must not be loaded");
                  if (JAVAHL.equals(id)) upstreamLoads++;
                  if (failing) throw new NoClassDefFoundError("missing adapter API");
                  return wrapper;
                }
                throw new AssertionError("Unexpected registry operation: " + method);
              }
            });
  }

  public static void main(String[] args) {
    ISVNClientWrapper wrapper =
        (ISVNClientWrapper)
            Proxy.newProxyInstance(
                JavaHLRegistrationTest.class.getClassLoader(),
                new Class<?>[] {ISVNClientWrapper.class},
                new InvocationHandler() {
                  public Object invoke(Object proxy, Method method, Object[] args) {
                    if ("getAdapterID".equals(method.getName())) return Activator.JAVAHL_CLIENT;
                    if ("setDisplayName".equals(method.getName())) return null;
                    throw new AssertionError("Unexpected JavaHL operation: " + method);
                  }
                });
    IConfigurationElement svnkit = config(SVN_KIT, null, false);
    IConfigurationElement broken = config(JAVAHL, null, true);
    IConfigurationElement javahl = config(JAVAHL, wrapper, false);
    if (!AdapterManager.loadJavaHlWrapper(new IConfigurationElement[] {svnkit, broken}).isEmpty()) {
      throw new AssertionError("No compatible JavaHL registration should survive");
    }
    Map<String, ISVNClientWrapper> result =
        AdapterManager.loadJavaHlWrapper(new IConfigurationElement[] {svnkit, broken, javahl});
    if (result.size() != 1 || result.get(Activator.JAVAHL_CLIENT) != wrapper) {
      throw new AssertionError("Only the supported JavaHL extension should be registered");
    }
    // The upstream extension may try to load JNI while being constructed. Selecting
    // the bundled implementation later would be too late to guarantee provenance.
    IConfigurationElement bundled = config(BUNDLED, wrapper, false);
    IConfigurationElement brokenBundled = config(BUNDLED, null, true);
    upstreamLoads = 0;
    for (IConfigurationElement[] elements :
        new IConfigurationElement[][] {
          {bundled}, {javahl, svnkit, bundled}, {bundled, svnkit, javahl}
        }) {
      result = AdapterManager.loadJavaHlWrapper(elements);
      if (result.size() != 1 || result.get(Activator.JAVAHL_CLIENT) != wrapper) {
        throw new AssertionError("The bundled JavaHL extension should be recognized");
      }
    }
    if (!AdapterManager.loadJavaHlWrapper(
            new IConfigurationElement[] {javahl, brokenBundled, svnkit}).isEmpty()) {
      throw new AssertionError("A broken bundled registration must not select a different adapter");
    }
    if (upstreamLoads != 0) {
      throw new AssertionError("The upstream extension was constructed alongside the bundled one");
    }
    System.out.println("JavaHL-only extension registration checks passed.");
  }
}
