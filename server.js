import express from 'express';
import cors from 'cors';
import fetch from 'node-fetch';
import * as cheerio from 'cheerio';

const app = express();
app.use(cors());
app.use(express.json());

const PORT = process.env.PORT || 3001;

// Health check endpoint
app.get('/', (req, res) => {
  res.json({ 
    status: 'OK', 
    message: 'RCB Ticket Scraper API is running',
    endpoints: {
      checkTickets: 'POST /api/check-tickets'
    }
  });
});

// Main scraping endpoint
app.post('/api/check-tickets', async (req, res) => {
  try {
    console.log('Checking BookMyShow for RCB tickets...');
    
    // Fetch BookMyShow sports page
    const response = await fetch('https://in.bookmyshow.com/explore/sports-bangalore', {
      headers: {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
      }
    });
    
    const html = await response.text();
    const $ = cheerio.load(html);
    
    const matches = [];
    
    // Try to find event cards - these selectors may need adjustment
    $('div[class*="event"], div[class*="card"], a[class*="event"], section[class*="list"] a').each((i, element) => {
      const $element = $(element);
      const text = $element.text().toLowerCase();
      
      // Look for RCB mentions
      if (text.includes('rcb') || text.includes('royal challengers') || text.includes('bangalore')) {
        const title = $element.find('[class*="title"], [class*="name"], h3, h2, h4').first().text().trim() || 
                     $element.text().trim().split('\n')[0];
        
        if (title && title.length > 5 && title.length < 200) {
          // Extract link
          let url = $element.attr('href') || '';
          if (url && !url.startsWith('http')) {
            url = 'https://in.bookmyshow.com' + url;
          }
          
          matches.push({
            id: `match-${Date.now()}-${i}`,
            matchTitle: title.trim(),
            venue: 'M. Chinnaswamy Stadium, Bangalore',
            date: 'Check BookMyShow for date',
            time: 'Check BookMyShow for time',
            priceRange: 'Check BookMyShow for pricing',
            availability: 'Available',
            bookingUrl: url || 'https://in.bookmyshow.com/explore/sports-bangalore',
            ticketsAvailable: true
          });
        }
      }
    });
    
    // Remove duplicates based on title
    const uniqueMatches = matches.filter((match, index, self) =>
      index === self.findIndex((m) => m.matchTitle === match.matchTitle)
    );
    
    console.log(`Found ${uniqueMatches.length} potential RCB matches`);
    
    res.json({
      success: true,
      timestamp: new Date().toISOString(),
      matches: uniqueMatches,
      message: uniqueMatches.length > 0 ? `Found ${uniqueMatches.length} potential matches!` : 'No RCB tickets available currently'
    });
    
  } catch (error) {
    console.error('Error scraping:', error);
    res.status(500).json({
      success: false,
      timestamp: new Date().toISOString(),
      matches: [],
      message: 'Error checking tickets: ' + error.message
    });
  }
});

app.listen(PORT, () => {
  console.log(`🚀 Server running on port ${PORT}`);
  console.log(`📍 Health check: http://localhost:${PORT}/`);
  console.log(`🎟️  Check tickets: POST http://localhost:${PORT}/api/check-tickets`);
});
