import { useEffect, useState } from "react";
import "@/App.css";
import axios from "axios";
import { Terminal, Activity, Ticket, Wifi, WifiOff, Bell, Play, Settings } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { ScrollArea } from "@/components/ui/scroll-area";
import { toast } from "sonner";
import { Toaster } from "@/components/ui/sonner";

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
const API = `${BACKEND_URL}/api`;

function App() {
  const [status, setStatus] = useState(null);
  const [logs, setLogs] = useState([]);
  const [notifications, setNotifications] = useState([]);
  const [slackWebhook, setSlackWebhook] = useState("");
  const [showConfig, setShowConfig] = useState(false);
  const [loading, setLoading] = useState(false);

  const fetchStatus = async () => {
    try {
      const response = await axios.get(`${API}/scraper/status`);
      setStatus(response.data);
    } catch (e) {
      console.error("Error fetching status:", e);
    }
  };

  const fetchLogs = async () => {
    try {
      const response = await axios.get(`${API}/scraper/logs?limit=30`);
      setLogs(response.data.logs || []);
    } catch (e) {
      console.error("Error fetching logs:", e);
    }
  };

  const fetchNotifications = async () => {
    try {
      const response = await axios.get(`${API}/notifications?limit=20`);
      setNotifications(response.data.notifications || []);
    } catch (e) {
      console.error("Error fetching notifications:", e);
    }
  };

  const triggerManualScrape = async () => {
    setLoading(true);
    try {
      await axios.post(`${API}/scraper/trigger`);
      toast.success("Manual scrape triggered successfully!");
      setTimeout(() => {
        fetchStatus();
        fetchLogs();
      }, 2000);
    } catch (e) {
      toast.error("Failed to trigger scrape");
      console.error("Error triggering scrape:", e);
    } finally {
      setLoading(false);
    }
  };

  const saveSlackWebhook = async () => {
    if (!slackWebhook.trim()) {
      toast.error("Please enter a valid Slack webhook URL");
      return;
    }
    try {
      await axios.post(`${API}/config/slack`, { webhook_url: slackWebhook });
      toast.success("Slack webhook saved! Check your Slack for a test message.");
      setShowConfig(false);
      fetchStatus();
    } catch (e) {
      toast.error("Failed to save Slack webhook");
      console.error("Error saving webhook:", e);
    }
  };

  useEffect(() => {
    fetchStatus();
    fetchLogs();
    fetchNotifications();

    const interval = setInterval(() => {
      fetchStatus();
      fetchLogs();
      fetchNotifications();
    }, 30000);

    return () => clearInterval(interval);
  }, []);

  const formatTimestamp = (timestamp) => {
    if (!timestamp) return "N/A";
    const date = new Date(timestamp);
    return date.toLocaleString('en-IN', { 
      timeZone: 'Asia/Kolkata',
      dateStyle: 'short',
      timeStyle: 'medium'
    });
  };

  return (
    <div className="min-h-screen bg-[#050505] text-white font-sans">
      <Toaster position="top-right" theme="dark" />
      
      {/* Header */}
      <header className="border-b border-white/10 bg-[#0A0A0A] px-4 py-4">
        <div className="max-w-7xl mx-auto flex items-center justify-between">
          <div className="flex items-center gap-3">
            <Terminal className="w-6 h-6 text-green-500" />
            <h1 className="text-xl font-bold uppercase tracking-widest" style={{ fontFamily: 'Barlow Condensed, sans-serif' }}>
              RCB TICKET SCRAPER
            </h1>
          </div>
          <Button
            data-testid="config-button"
            onClick={() => setShowConfig(!showConfig)}
            className="bg-transparent border border-green-600/50 text-green-500 hover:bg-green-950/30 uppercase tracking-wider rounded-none"
          >
            <Settings className="w-4 h-4 mr-2" />
            Config
          </Button>
        </div>
      </header>

      {/* Slack Config Section */}
      {showConfig && (
        <div className="bg-[#0A0A0A] border-b border-white/10 px-4 py-6">
          <div className="max-w-7xl mx-auto">
            <h3 className="text-xs text-green-500/70 mb-4 uppercase tracking-widest font-mono border-b border-white/5 pb-2">
              SLACK WEBHOOK CONFIGURATION
            </h3>
            <div className="flex gap-3">
              <Input
                data-testid="slack-webhook-input"
                type="text"
                placeholder="https://hooks.slack.com/services/YOUR/WEBHOOK/URL"
                value={slackWebhook}
                onChange={(e) => setSlackWebhook(e.target.value)}
                className="bg-black border-white/20 text-white font-mono focus:border-green-500 focus:ring-1 focus:ring-green-500/50 rounded-none placeholder:text-zinc-700"
              />
              <Button
                data-testid="save-webhook-button"
                onClick={saveSlackWebhook}
                className="bg-green-600 hover:bg-green-500 text-black font-bold uppercase tracking-wider px-6 rounded-none"
              >
                Save
              </Button>
            </div>
            <p className="text-xs text-zinc-500 mt-2 font-mono">
              Get your Slack webhook URL from: Slack → Apps → Incoming Webhooks
            </p>
          </div>
        </div>
      )}

      {/* Main Dashboard */}
      <main className="max-w-7xl mx-auto p-4 md:p-8">
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          
          {/* Status Card */}
          <div className="lg:col-span-2 bg-[#0A0A0A] border border-white/10 p-6 relative overflow-hidden group hover:border-green-500/30 transition-colors duration-300">
            <div 
              className="absolute inset-0 opacity-20 bg-cover bg-center"
              style={{ backgroundImage: "url('https://images.unsplash.com/photo-1750716413756-b66624b64ce4?crop=entropy&cs=srgb&fm=jpg&q=85')" }}
            />
            <div className="absolute inset-0 bg-gradient-to-br from-black/90 via-black/80 to-transparent" />
            
            <div className="relative z-10">
              <div className="flex items-center justify-between mb-6">
                <h2 className="text-xs text-green-500/70 uppercase tracking-widest font-mono border-b border-white/5 pb-2">
                  SCRAPER STATUS
                </h2>
                <div className="flex items-center gap-2">
                  {status?.is_running ? (
                    <>
                      <div className="h-3 w-3 rounded-full bg-green-500 animate-pulse" style={{ boxShadow: '0 0 10px #22c55e' }} data-testid="status-active" />
                      <Wifi className="w-4 h-4 text-green-500" />
                    </>
                  ) : (
                    <>
                      <div className="h-3 w-3 rounded-full bg-zinc-700" data-testid="status-inactive" />
                      <WifiOff className="w-4 h-4 text-zinc-700" />
                    </>
                  )}
                </div>
              </div>

              <div className="space-y-4">
                <div>
                  <p className="text-4xl font-bold mb-2" style={{ fontFamily: 'Barlow Condensed, sans-serif' }}>
                    {status?.tickets_found ? (
                      <span className="text-green-500" data-testid="tickets-status-found">TICKETS FOUND!</span>
                    ) : (
                      <span className="text-zinc-400" data-testid="tickets-status-none">NO TICKETS YET</span>
                    )}
                  </p>
                  <p className="text-sm text-zinc-500 font-mono">Monitoring RCB IPL tickets in Bangalore</p>
                </div>

                <div className="grid grid-cols-2 gap-4 pt-4 border-t border-white/10">
                  <div>
                    <p className="text-xs text-zinc-500 uppercase tracking-wide font-mono">Last Check</p>
                    <p className="text-sm text-green-500 font-mono mt-1" data-testid="last-check-time">
                      {status?.last_check ? formatTimestamp(status.last_check) : 'Never'}
                    </p>
                  </div>
                  <div>
                    <p className="text-xs text-zinc-500 uppercase tracking-wide font-mono">Next Check</p>
                    <p className="text-sm text-green-500 font-mono mt-1" data-testid="next-check-time">
                      {status?.next_check ? formatTimestamp(status.next_check) : 'N/A'}
                    </p>
                  </div>
                  <div>
                    <p className="text-xs text-zinc-500 uppercase tracking-wide font-mono">Slack Status</p>
                    <p className="text-sm font-mono mt-1" data-testid="slack-status">
                      {status?.slack_configured ? (
                        <span className="text-green-500">CONFIGURED</span>
                      ) : (
                        <span className="text-red-500">NOT CONFIGURED</span>
                      )}
                    </p>
                  </div>
                  <div>
                    <p className="text-xs text-zinc-500 uppercase tracking-wide font-mono">Email Status</p>
                    <p className="text-sm font-mono mt-1" data-testid="email-status">
                      {status?.email_configured ? (
                        <span className="text-green-500">ACTIVE</span>
                      ) : (
                        <span className="text-red-500">DISABLED</span>
                      )}
                    </p>
                  </div>
                  <div className="col-span-2">
                    <p className="text-xs text-zinc-500 uppercase tracking-wide font-mono">Email Recipient</p>
                    <p className="text-sm text-green-500 font-mono mt-1" data-testid="email-recipient">
                      {status?.email_recipient || 'Not configured'}
                    </p>
                  </div>
                  <div>
                    <p className="text-xs text-zinc-500 uppercase tracking-wide font-mono">System</p>
                    <p className="text-sm text-green-500 font-mono mt-1" data-testid="system-status">
                      {status?.is_running ? 'ACTIVE' : 'IDLE'}
                    </p>
                  </div>
                </div>

                <Button
                  data-testid="manual-trigger-button"
                  onClick={triggerManualScrape}
                  disabled={loading}
                  className="w-full bg-green-600 hover:bg-green-500 text-black font-bold uppercase tracking-wider py-6 rounded-none mt-4"
                >
                  <Play className="w-5 h-5 mr-2" />
                  {loading ? 'SCANNING...' : 'TRIGGER MANUAL SCAN'}
                </Button>
              </div>
            </div>
          </div>

          {/* Notifications Card */}
          <div className="bg-[#0A0A0A] border border-white/10 p-6">
            <div className="flex items-center gap-2 mb-4">
              <Bell className="w-4 h-4 text-green-500" />
              <h2 className="text-xs text-green-500/70 uppercase tracking-widest font-mono">
                NOTIFICATIONS
              </h2>
            </div>
            <ScrollArea className="h-[300px]" data-testid="notifications-list">
              {notifications.length === 0 ? (
                <p className="text-sm text-zinc-600 font-mono">No notifications yet</p>
              ) : (
                <div className="space-y-3">
                  {notifications.map((notif, idx) => (
                    <div key={notif.id || idx} className="border-l-2 border-green-500/30 pl-3 py-2" data-testid={`notification-${idx}`}>
                      <p className="text-xs text-zinc-500 font-mono">{formatTimestamp(notif.timestamp)}</p>
                      <p className="text-sm text-white font-mono mt-1 leading-tight">{notif.message}</p>
                      <span className={`text-xs font-mono mt-1 inline-block ${
                        notif.status === 'success' ? 'text-green-500' : 'text-red-500'
                      }`}>
                        [{notif.status.toUpperCase()}]
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </ScrollArea>
          </div>

          {/* Logs Card */}
          <div className="lg:col-span-3 bg-[#0A0A0A] border border-white/10 p-6">
            <div className="flex items-center gap-2 mb-4">
              <Activity className="w-4 h-4 text-green-500" />
              <h2 className="text-xs text-green-500/70 uppercase tracking-widest font-mono border-b border-white/5 pb-2">
                SCRAPING LOGS [TERMINAL]
              </h2>
            </div>
            <ScrollArea className="h-[400px] bg-black/50 border border-white/5 p-4" data-testid="logs-terminal">
              {logs.length === 0 ? (
                <p className="text-sm text-green-500/50 font-mono">$ Waiting for logs...</p>
              ) : (
                <div className="space-y-1">
                  {logs.map((log, idx) => (
                    <div key={log.id || idx} className="font-mono text-xs" data-testid={`log-${idx}`}>
                      <span className="text-zinc-600">[{formatTimestamp(log.timestamp)}]</span>
                      <span className={`ml-2 ${
                        log.status === 'success' ? 'text-green-500' : 'text-red-500'
                      }`}>
                        [{log.status.toUpperCase()}]
                      </span>
                      <span className="ml-2 text-green-400">{log.message}</span>
                      {log.tickets_found && (
                        <span className="ml-2 text-yellow-400 animate-pulse">🎫 TICKETS DETECTED</span>
                      )}
                    </div>
                  ))}
                  <div className="text-green-500 animate-pulse mt-2">█</div>
                </div>
              )}
            </ScrollArea>
          </div>
        </div>

        {/* Footer Info */}
        <div className="mt-8 border-t border-white/10 pt-6">
          <div className="flex items-center justify-between">
            <p className="text-xs text-zinc-600 font-mono">
              Monitoring BookMyShow every 45 minutes for RCB IPL tickets in Bangalore
            </p>
            <div className="flex items-center gap-2">
              <Ticket className="w-4 h-4 text-green-500/50" />
              <p className="text-xs text-zinc-600 font-mono">RCB TICKET COMMAND CENTER</p>
            </div>
          </div>
        </div>
      </main>
    </div>
  );
}

export default App;